"""Runtime outage detection, archive persistence and notifications."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, State, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    BACKUP_CONFIRM_TIMEOUT,
    CONF_BACKUP_ENTITY,
    CONF_BATTERY_CAPACITY_KWH,
    CONF_BATTERY_EFFICIENCY,
    CONF_BATTERY_MIN_SOC,
    CONF_BATTERY_RUNTIME_MODE,
    CONF_BATTERY_SOC_ENTITY,
    CONF_GRID_ENTITY,
    CONF_LOAD_POWER_ENTITY,
    CONF_NOTIFICATION_SETTINGS,
    CONF_NOTIFY_SERVICE,
    CONF_RUNTIME_ENTITY,
    CONF_RUNTIME_SETTINGS,
    DEFAULT_HISTORY_LIMIT,
    DOMAIN,
    END_CONFIRM_DELAY,
    END_SOURCES,
    EVENT_IMPORT_COMPLETED,
    EVENT_OUTAGE_FINISHED,
    EVENT_OUTAGE_STARTED,
    EVENT_POWER_LOST,
    EVENT_POWER_RESTORED,
    GRID_STATE_OFF,
    GRID_STATE_ON,
    NOTIFICATION_STATE_KEY,
    NOTIFICATION_STATE_VERSION,
    RUNTIME_MODE_DISABLED,
    RUNTIME_MODE_ESTIMATE,
    RUNTIME_MODE_SENSOR,
    RUNTIME_MODES,
    START_CONFIRM_DELAY,
    START_SOURCES,
    STATE_BATTERY,
    STATE_GRID,
    STATE_UNKNOWN,
    STORAGE_KEY,
    STORAGE_VERSION,
    TICK_INTERVAL,
)
from .notification_settings import (
    build_configured_payload,
    normalize_notification_settings,
    normalize_runtime_settings,
    normalized_cycle_state,
)
from .notifications import (
    async_get_notification_catalog,
    build_notification_payload,
    resolve_notification_language,
)
from .runtime import (
    MAX_RUNTIME_INPUT_AGE_SECONDS,
    RUNTIME_STATUS_DISABLED,
    RUNTIME_STATUS_NOT_CONFIGURED,
    RUNTIME_STATUS_OK,
    estimate_runtime,
    runtime_from_entity,
)
from .runtime_sources import calculate_simple_runtime
from .stats import (
    build_stats,
    finish_event,
    format_clock,
    format_duration_notification,
    make_event,
    normalize_import_event,
    open_events,
    parse_ts,
    to_iso,
)

_LOGGER = logging.getLogger(__name__)

UNKNOWN_ORIGINS: tuple[str | None, ...] = ("unavailable", "unknown", None)


def normalize_notify_service(value: str | None) -> str:
    """Return the notify service name without the ``notify.`` prefix."""
    text = (value or "").strip().lower()
    if text.startswith("notify."):
        text = text[len("notify.") :]
    return text


def runtime_signal(entry_id: str) -> str:
    return f"{DOMAIN}_update_{entry_id}"


def _state_value(state: State | None) -> str | None:
    return state.state if state is not None else None


def _optional_entity(value: Any) -> str | None:
    text = str(value or "").strip().lower()
    return text or None


def _optional_float(value: Any) -> float | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def infer_runtime_mode(config: Mapping[str, Any]) -> str:
    """Return the configured runtime mode or infer one for pre-2.0.1 entries."""
    raw = str(config.get(CONF_BATTERY_RUNTIME_MODE) or "").strip().lower()
    if raw in RUNTIME_MODES:
        return raw
    if _optional_entity(config.get(CONF_RUNTIME_ENTITY)):
        return RUNTIME_MODE_SENSOR
    if any(
        config.get(key) not in (None, "")
        for key in (
            CONF_LOAD_POWER_ENTITY,
            CONF_BATTERY_SOC_ENTITY,
            CONF_BATTERY_CAPACITY_KWH,
            CONF_BATTERY_MIN_SOC,
            CONF_BATTERY_EFFICIENCY,
        )
    ):
        return RUNTIME_MODE_ESTIMATE
    return RUNTIME_MODE_DISABLED


def _state_reported_at(state: State | None) -> Any:
    if state is None:
        return None
    reported = getattr(state, "last_reported", None)
    if reported is None:
        reported = getattr(state, "last_updated", None)
    return reported


class OutageManager:
    """Owns the outage archive, state machine, timers and notifications."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        config = {**entry.data, **entry.options}
        self.grid_entity: str = str(config.get(CONF_GRID_ENTITY, ""))
        backup = str(config.get(CONF_BACKUP_ENTITY) or "").strip()
        self.backup_entity: str | None = backup or None
        self.notify_service: str = normalize_notify_service(config.get(CONF_NOTIFY_SERVICE))
        self.battery_runtime_mode: str = infer_runtime_mode(config)
        self.runtime_entity: str | None = _optional_entity(config.get(CONF_RUNTIME_ENTITY))
        self.load_power_entity: str | None = _optional_entity(config.get(CONF_LOAD_POWER_ENTITY))
        self.battery_soc_entity: str | None = _optional_entity(config.get(CONF_BATTERY_SOC_ENTITY))
        self.battery_capacity_kwh: float | None = _optional_float(
            config.get(CONF_BATTERY_CAPACITY_KWH)
        )
        self.battery_min_soc: float | None = _optional_float(config.get(CONF_BATTERY_MIN_SOC))
        self.battery_efficiency: float | None = _optional_float(config.get(CONF_BATTERY_EFFICIENCY))
        self.runtime_settings: dict[str, Any] = normalize_runtime_settings(
            config.get(CONF_RUNTIME_SETTINGS)
        )
        self.notification_settings: dict[str, Any] | None = self._load_notification_settings(
            config.get(CONF_NOTIFICATION_SETTINGS)
        )
        self._runtime_entities: list[str] = self._active_runtime_entities()
        try:
            self.tz: Any = ZoneInfo(hass.config.time_zone)
        except Exception:  # pragma: no cover - invalid zone falls back to local
            self.tz = datetime.now().astimezone().tzinfo
        self._store: Store = Store(
            hass, STORAGE_VERSION, STORAGE_KEY.format(entry_id=entry.entry_id)
        )
        self._notification_state_store: Store = Store(
            hass,
            NOTIFICATION_STATE_VERSION,
            NOTIFICATION_STATE_KEY.format(entry_id=entry.entry_id),
        )
        self.events: list[dict[str, Any]] = []
        self._archive_error: str | None = None
        self._unsub_states: CALLBACK_TYPE | None = None
        self._unsub_runtime_states: CALLBACK_TYPE | None = None
        self._unsub_runtime_stale: CALLBACK_TYPE | None = None
        self._unsub_soc_states: CALLBACK_TYPE | None = None
        self._timers: dict[str, CALLBACK_TYPE] = {}
        self._tick_unsub: CALLBACK_TYPE | None = None
        self._tick_active = False
        self._stopped = False
        self._lock = asyncio.Lock()
        self._soc_lock = asyncio.Lock()
        self._soc_cycle_id: str | None = None
        self._soc_handled_ids: set[str] = set()
        self._soc_last: float | None = None

        self._start_stage = "idle"  # idle | confirming | waiting_backup
        self._start_origin: str | None = None
        self._start_source: str | None = None
        self._pending_start_ts: datetime | None = None
        self._backup_event: asyncio.Event | None = None

        self._end_pending: dict[str, Any] | None = None

    def _load_notification_settings(self, raw: Any) -> dict[str, Any] | None:
        if raw is None:
            return None
        language = "pl" if getattr(self.hass.config, "language", None) == "pl" else "en"
        try:
            return normalize_notification_settings(raw, language)
        except ValueError as err:
            _LOGGER.warning("Ignoring invalid stored notification settings: %s", err)
            return None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    async def async_start(self) -> None:
        """Load the archive, subscribe to entities and reconcile state."""
        await self._async_load()
        await self._async_load_notification_state()
        watched = [self.grid_entity]
        if self.backup_entity:
            watched.append(self.backup_entity)
        self._unsub_states = async_track_state_change_event(
            self.hass, watched, self._handle_state_event
        )
        self._subscribe_soc_state()
        if self._runtime_entities and self.battery_runtime_mode != RUNTIME_MODE_DISABLED:
            self._unsub_runtime_states = async_track_state_change_event(
                self.hass, self._runtime_entities, self._handle_runtime_state_event
            )
            self._schedule_runtime_stale_check()
        grid_state = self.hass.states.get(self.grid_entity)
        grid_value = _state_value(grid_state)
        if self.ongoing:
            self._start_ticker()
            if grid_value == GRID_STATE_ON:
                async with self._lock:
                    await self._async_close_event(
                        self._now(),
                        "startup",
                        notification="power_restored_startup",
                    )
        elif grid_value == GRID_STATE_OFF and grid_state is not None:
            await self._async_handle_grid_off("unavailable", grid_state)
        self._schedule_midnight()
        self._notify_listeners()

    @callback
    def async_stop(self) -> None:
        """Cancel every timer and detach state listeners."""
        self._stopped = True
        if self._unsub_states is not None:
            self._unsub_states()
            self._unsub_states = None
        if self._unsub_runtime_states is not None:
            self._unsub_runtime_states()
            self._unsub_runtime_states = None
        if self._unsub_runtime_stale is not None:
            self._unsub_runtime_stale()
            self._unsub_runtime_stale = None
        if self._unsub_soc_states is not None:
            self._unsub_soc_states()
            self._unsub_soc_states = None
        for cancel in list(self._timers.values()):
            cancel()
        self._timers.clear()
        if self._tick_unsub is not None:
            self._tick_unsub()
            self._tick_unsub = None
        self._tick_active = False
        self._start_stage = "idle"
        self._backup_event = None

    # ------------------------------------------------------------------
    # Configurable notification settings and SOC cycle persistence
    # ------------------------------------------------------------------
    def _ongoing_event(self) -> dict[str, Any] | None:
        pending = open_events(self._valid_events())
        if not pending:
            return None
        pending.sort(key=lambda item: parse_ts(item.get("start"), self.tz, self._now()))
        return pending[0]

    def _soc_entity_id(self) -> str | None:
        entity_id = self.runtime_settings.get("soc_entity")
        return entity_id if isinstance(entity_id, str) and entity_id else None

    def _soc_from_state(self, state: State | None) -> float | None:
        if state is None:
            return None
        attrs = state.attributes or {}
        if str(attrs.get("unit_of_measurement") or "").strip() != "%":
            return None
        raw = str(state.state or "").strip().lower()
        if raw in ("", "unknown", "unavailable", "none"):
            return None
        try:
            value = float(raw)
        except ValueError:
            return None
        if 0 <= value <= 100:
            return value
        return None

    def _current_soc(self) -> float | None:
        entity_id = self._soc_entity_id()
        if not entity_id:
            return None
        return self._soc_from_state(self.hass.states.get(entity_id))

    async def _async_save_notification_state(self) -> None:
        await self._notification_state_store.async_save(
            {
                "cycle_id": self._soc_cycle_id,
                "handled_ids": sorted(self._soc_handled_ids),
                "last_soc": self._soc_last,
            }
        )

    async def _async_load_notification_state(self) -> None:
        try:
            data = await self._notification_state_store.async_load()
        except Exception:  # noqa: BLE001 - corrupt state must not block outage detection
            _LOGGER.warning("Unable to read persisted SOC notification state; resetting")
            data = None
        state = normalized_cycle_state(data)
        event = self._ongoing_event()
        event_id = str(event["id"]) if event and event.get("id") else None
        changed = False
        if event_id is not None and state["cycle_id"] == event_id:
            self._soc_cycle_id = event_id
            self._soc_handled_ids = set(state["handled_ids"])
            self._soc_last = state["last_soc"]
            if self._soc_last is None:
                self._soc_last = self._current_soc()
                changed = True
        elif self.notification_settings is not None:
            self._soc_cycle_id = event_id
            self._soc_handled_ids = set()
            self._soc_last = self._current_soc() if event_id is not None else None
            changed = (
                state["cycle_id"] is not None
                or bool(state["handled_ids"])
                or state["last_soc"] is not None
            )
        else:
            self._soc_cycle_id = None
            self._soc_handled_ids = set()
            self._soc_last = None
        if changed:
            await self._async_save_notification_state()

    async def _async_begin_soc_cycle(self, cycle_id: str) -> None:
        async with self._soc_lock:
            self._soc_cycle_id = cycle_id
            self._soc_handled_ids = set()
            self._soc_last = self._current_soc()
            await self._async_save_notification_state()

    async def _async_end_soc_cycle(self) -> None:
        async with self._soc_lock:
            if self._soc_cycle_id is None and not self._soc_handled_ids and self._soc_last is None:
                return
            self._soc_cycle_id = None
            self._soc_handled_ids = set()
            self._soc_last = None
            await self._async_save_notification_state()

    def _subscribe_soc_state(self) -> None:
        if self._unsub_soc_states is not None:
            self._unsub_soc_states()
            self._unsub_soc_states = None
        entity_id = self._soc_entity_id()
        thresholds = (
            self.notification_settings.get("soc_thresholds", [])
            if self.notification_settings is not None
            else []
        )
        if entity_id and thresholds and not self._stopped:
            self._unsub_soc_states = async_track_state_change_event(
                self.hass, [entity_id], self._handle_soc_state_event
            )

    @callback
    def _handle_soc_state_event(self, event: Event[Event]) -> None:
        data = event.data
        new_state = data.get("new_state")
        value = self._soc_from_state(new_state)
        if value is None:
            return
        self.hass.async_create_task(self._async_process_soc_value(value))

    def _soc_notifications_allowed(self) -> bool:
        return (
            self.ongoing
            and self._grid_state_value() == GRID_STATE_OFF
            and self.backup_active() is True
        )

    async def _async_process_soc_value(self, value: float) -> None:
        crossed: list[dict[str, Any]] = []
        allowed = False
        async with self._soc_lock:
            if self._stopped or self._soc_cycle_id is None:
                return
            if self.notification_settings is None:
                return
            previous = self._soc_last
            if previous is None:
                self._soc_last = value
                await self._async_save_notification_state()
                return
            if value == previous:
                return
            if value < previous:
                for item in self.notification_settings.get("soc_thresholds", []):
                    if not item.get("enabled"):
                        continue
                    item_id = str(item["id"])
                    level = float(item["soc"])
                    if item_id not in self._soc_handled_ids and previous > level and value <= level:
                        crossed.append(item)
                        self._soc_handled_ids.add(item_id)
                allowed = self._soc_notifications_allowed()
            self._soc_last = value
            await self._async_save_notification_state()
        for item in crossed:
            if allowed:
                await self._async_notify_configured("soc", threshold=item)

    async def async_apply_settings(
        self,
        runtime_settings: dict[str, Any],
        notification_settings: dict[str, Any] | None,
    ) -> None:
        """Apply validated settings from the card editor without touching archive."""
        previous_soc_entity = self._soc_entity_id()
        self.runtime_settings = normalize_runtime_settings(runtime_settings)
        self.notification_settings = notification_settings
        self._subscribe_soc_state()
        if notification_settings is None:
            await self._async_end_soc_cycle()
            return
        event = self._ongoing_event()
        event_id = str(event["id"]) if event and event.get("id") else None
        async with self._soc_lock:
            if event_id is None:
                self._soc_cycle_id = None
                self._soc_handled_ids = set()
                self._soc_last = None
            elif self._soc_cycle_id != event_id:
                self._soc_cycle_id = event_id
                self._soc_handled_ids = set()
                self._soc_last = self._current_soc()
            elif previous_soc_entity != self._soc_entity_id():
                self._soc_last = self._current_soc()
            await self._async_save_notification_state()

    # ------------------------------------------------------------------
    # Basic accessors
    # ------------------------------------------------------------------
    def _now(self) -> datetime:
        return dt_util.now().astimezone(self.tz)

    def _floor_local(self, value: datetime) -> datetime:
        local = value.astimezone(self.tz)
        return datetime.fromtimestamp(int(local.timestamp()), self.tz)

    @property
    def ongoing(self) -> bool:
        return bool(open_events(self._valid_events()))

    def _valid_events(self) -> list[dict[str, Any]]:
        return [event for event in self.events if isinstance(event, dict)]

    def _grid_state_value(self) -> str | None:
        return _state_value(self.hass.states.get(self.grid_entity))

    def _backup_state_value(self) -> str | None:
        if not self.backup_entity:
            return None
        return _state_value(self.hass.states.get(self.backup_entity))

    @property
    def grid_state(self) -> str | None:
        return self._grid_state_value()

    @property
    def backup_state(self) -> str | None:
        return self._backup_state_value()

    def backup_active(self) -> bool | None:
        """Return True/False when the backup entity reported on/off, else None."""
        if not self.backup_entity:
            return None
        value = self._backup_state_value()
        if value == GRID_STATE_ON:
            return True
        if value == GRID_STATE_OFF:
            return False
        return None

    def power_source(self) -> str:
        backup = self.backup_active()
        if backup is True:
            return STATE_BATTERY
        if self._grid_state_value() == GRID_STATE_ON:
            return STATE_GRID
        return STATE_UNKNOWN

    def _active_runtime_entities(self) -> list[str]:
        if self.battery_runtime_mode == RUNTIME_MODE_SENSOR:
            candidates: tuple[str | None, ...] = (self.runtime_entity,)
        elif self.battery_runtime_mode == RUNTIME_MODE_ESTIMATE:
            candidates = (self.load_power_entity, self.battery_soc_entity)
        else:
            candidates = ()
        return list(dict.fromkeys(entity for entity in candidates if entity))

    def _runtime_freshness_deadline(self) -> float | None:
        deadlines: list[float] = []
        for entity_id in self._active_runtime_entities():
            state = self.hass.states.get(entity_id)
            reported = _state_reported_at(state)
            if reported is None:
                continue
            try:
                timestamp = (
                    reported.timestamp() if hasattr(reported, "timestamp") else float(reported)
                )
            except (TypeError, ValueError, OverflowError):
                continue
            deadlines.append(timestamp + MAX_RUNTIME_INPUT_AGE_SECONDS)
        return min(deadlines) if deadlines else None

    @callback
    def _schedule_runtime_stale_check(self) -> None:
        if self._unsub_runtime_stale is not None:
            self._unsub_runtime_stale()
            self._unsub_runtime_stale = None
        if self._stopped or self.battery_runtime_mode == RUNTIME_MODE_DISABLED:
            return
        deadline = self._runtime_freshness_deadline()
        if deadline is None:
            return
        delay = deadline - dt_util.utcnow().timestamp()
        if delay <= 0:
            return

        @callback
        def _expired(_now: datetime) -> None:
            self._unsub_runtime_stale = None
            if not self._stopped:
                self._notify_listeners()

        self._unsub_runtime_stale = async_call_later(self.hass, delay + 0.05, _expired)

    def battery_runtime(self) -> dict[str, Any]:
        """Return hold-up time for the selected mode.

        ``disabled`` returns immediately without reading inputs. ``sensor`` uses
        the existing whole-home runtime sensor. ``estimate`` uses only the live
        load and SOC states, usable capacity and calculation parameters; stale
        or invalid inputs never produce a value.
        """
        mode = self.battery_runtime_mode
        base: dict[str, Any] = {
            "mode": mode,
            "enabled": mode != RUNTIME_MODE_DISABLED,
            "value": None,
            "source": "none",
            "status": RUNTIME_STATUS_DISABLED,
            "load_power_w": None,
            "soc_percent": None,
            "available_energy_wh": None,
        }
        if mode == RUNTIME_MODE_DISABLED:
            return base
        if mode == RUNTIME_MODE_SENSOR:
            base.update(
                {
                    "runtime_entity": self.runtime_entity,
                    "source": "runtime_entity",
                    "status": RUNTIME_STATUS_NOT_CONFIGURED,
                }
            )
            if not self.runtime_entity:
                return base
            state = self.hass.states.get(self.runtime_entity)
            unit = state.attributes.get("unit_of_measurement") if state is not None else None
            value = state.state if state is not None else None
            seconds, status = runtime_from_entity(
                value,
                unit,
                reported_at=_state_reported_at(state),
                now=dt_util.utcnow(),
            )
            base.update(
                {
                    "status": status,
                    "value": seconds if status == RUNTIME_STATUS_OK else None,
                }
            )
            return base
        base.update(
            {
                "load_power_entity": self.load_power_entity,
                "battery_soc_entity": self.battery_soc_entity,
                "capacity_kwh": self.battery_capacity_kwh,
                "min_soc_percent": self.battery_min_soc,
                "efficiency_percent": self.battery_efficiency,
                "source": "estimate",
                "status": RUNTIME_STATUS_NOT_CONFIGURED,
            }
        )
        if not (
            self.load_power_entity
            and self.battery_soc_entity
            and self.battery_capacity_kwh is not None
        ):
            return base
        load_state = self.hass.states.get(self.load_power_entity)
        soc_state = self.hass.states.get(self.battery_soc_entity)
        estimate = estimate_runtime(
            load_value=load_state.state if load_state is not None else None,
            load_unit=(
                load_state.attributes.get("unit_of_measurement") if load_state is not None else None
            ),
            soc_value=soc_state.state if soc_state is not None else None,
            soc_unit=(
                soc_state.attributes.get("unit_of_measurement") if soc_state is not None else None
            ),
            capacity_kwh=self.battery_capacity_kwh,
            min_soc_percent=self.battery_min_soc,
            efficiency_percent=self.battery_efficiency,
            load_reported_at=_state_reported_at(load_state),
            soc_reported_at=_state_reported_at(soc_state),
            now=dt_util.utcnow(),
        )
        base.update(estimate)
        base["source"] = "estimate"
        return base

    @callback
    def _handle_runtime_state_event(self, event: Event[Event]) -> None:
        """Refresh listeners when a battery runtime input changes.

        Runtime inputs are presentation data only; outage detection, archive and
        notifications keep depending exclusively on the grid and backup entities.
        """
        del event
        self._schedule_runtime_stale_check()
        self._notify_listeners()

    def stats(self) -> dict[str, Any]:
        return build_stats(
            self.events,
            self._now(),
            self.tz,
            limit=DEFAULT_HISTORY_LIMIT,
            archive_error=self._archive_error,
            language=self.hass.config.language or "en",
        )

    # ------------------------------------------------------------------
    # Storage
    # ------------------------------------------------------------------
    async def _async_load(self) -> None:
        try:
            data = await self._store.async_load()
        except Exception:  # noqa: BLE001 - corrupt store must not break setup
            _LOGGER.exception("Unable to read the Power Outages archive store")
            self.events = []
            self._archive_error = "Unable to read outage archive store"
            return
        events: list[dict[str, Any]] = []
        if isinstance(data, dict):
            raw = data.get("events", [])
            if isinstance(raw, list):
                events = [event for event in raw if isinstance(event, dict)]
        elif isinstance(data, list):
            events = [event for event in data if isinstance(event, dict)]
        self.events = events
        self._archive_error = None

    async def _async_save(self) -> None:
        await self._store.async_save(
            {
                "schema": STORAGE_VERSION,
                "updated_at": to_iso(self._now()),
                "events": self.events,
            }
        )
        self._archive_error = None

    # ------------------------------------------------------------------
    # Timers and notifications
    # ------------------------------------------------------------------
    def _cancel_timer(self, key: str) -> None:
        cancel = self._timers.pop(key, None)
        if cancel is not None:
            cancel()

    def _schedule_timer(self, key: str, delay: float, action: Callable[[], None]) -> None:
        self._cancel_timer(key)

        @callback
        def _fire(_now: datetime) -> None:
            self._timers.pop(key, None)
            if not self._stopped:
                action()

        self._timers[key] = async_call_later(self.hass, delay, _fire)

    def _notify_listeners(self) -> None:
        async_dispatcher_send(self.hass, runtime_signal(self.entry.entry_id))

    def _fire(self, event_type: str, data: dict[str, Any]) -> None:
        payload = {"entry_id": self.entry.entry_id, **data}
        self.hass.bus.async_fire(event_type, payload)

    def notification_language(self) -> str:
        """Return the notification catalog language from Home Assistant's config.

        HA Core 2026.12 provides the configured instance language through
        ``hass.config.language``. It does not persist a per-user UI language in
        the auth user or mobile_app registration, and the integration must not
        read browser storage or guess from the operating system. A single
        recipient therefore uses this configured language; any value other than
        exact ``pl`` (or a missing value) falls back to English.
        """
        return resolve_notification_language(self.hass.config.language)

    async def _async_notify(self, kind: str, **values: Any) -> None:
        if not self.notify_service:
            return
        try:
            catalog = await async_get_notification_catalog(self.hass, self.notification_language())
            payload = build_notification_payload(catalog, kind, values)
        except Exception:  # noqa: BLE001 - notifications must never stop detection
            _LOGGER.exception("Unable to build notification through notify.%s", self.notify_service)
            return
        if payload is None:
            _LOGGER.warning(
                "Notification template %s is unavailable for language %s; notification skipped",
                kind,
                self.notification_language(),
            )
            return
        if kind == "power_lost" and self.notify_service.startswith("mobile_app_"):
            payload["data"] = {"push": {"interruption-level": "critical"}}
        if not self.hass.services.has_service("notify", self.notify_service):
            _LOGGER.warning(
                "Notify service notify.%s is not available; notification skipped",
                self.notify_service,
            )
            return
        try:
            await self.hass.services.async_call(
                "notify", self.notify_service, payload, blocking=True
            )
        except Exception:  # noqa: BLE001 - notifications must never stop detection
            _LOGGER.exception("Failed to send notification through notify.%s", self.notify_service)

    def _format_notification_number(
        self, value: float | int, language: str, *, decimals: int, trim: bool = False
    ) -> str:
        text = f"{float(value):.{decimals}f}"
        if trim:
            text = text.rstrip("0").rstrip(".")
        return text.replace(".", ",") if language == "pl" else text

    @staticmethod
    def _format_runtime_clock(seconds: float | int) -> str:
        total = max(0, int(round(seconds)))
        hours, remainder = divmod(total, 3600)
        minutes, secs = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    def _notification_variables(
        self,
        *,
        event: dict[str, Any] | None = None,
        duration_seconds: float | int | None = None,
        threshold: dict[str, Any] | None = None,
    ) -> dict[str, str]:
        language = self.notification_language()
        result: dict[str, Any] = {}
        if self.runtime_settings:
            try:
                result = calculate_simple_runtime(self.hass, self.runtime_settings, {}, None)
            except Exception:  # noqa: BLE001 - message variables are best effort
                result = {}

        soc = result.get("soc_percent")
        if not isinstance(soc, int | float):
            soc = self._current_soc()
        capacity = result.get("capacity_kwh")
        load_kw = result.get("load_power_kw")
        runtime_text = "—"
        if result.get("status") == RUNTIME_STATUS_OK and isinstance(
            result.get("value"), int | float
        ):
            runtime_text = self._format_runtime_clock(result["value"])

        if duration_seconds is None and event is not None:
            if isinstance(event.get("duration_seconds"), int | float):
                duration_seconds = event["duration_seconds"]
            elif event.get("start"):
                try:
                    started = parse_ts(event["start"], self.tz, self._now())
                    duration_seconds = max(0, int((self._now() - started).total_seconds()))
                except (TypeError, ValueError, OverflowError):
                    duration_seconds = None
        if duration_seconds is None and threshold is not None:
            ongoing = self._ongoing_event()
            if ongoing is not None:
                try:
                    started = parse_ts(ongoing.get("start"), self.tz, self._now())
                    duration_seconds = max(0, int((self._now() - started).total_seconds()))
                except (TypeError, ValueError, OverflowError):
                    duration_seconds = None

        variables: dict[str, str] = {
            "soc": (
                self._format_notification_number(soc, language, decimals=1, trim=True)
                if isinstance(soc, int | float)
                else "—"
            ),
            "duration": (
                format_duration_notification(duration_seconds, language)
                if isinstance(duration_seconds, int | float)
                else "—"
            ),
            "load": (
                f"{self._format_notification_number(load_kw, language, decimals=1)} kW"
                if isinstance(load_kw, int | float)
                else "—"
            ),
            "runtime": runtime_text,
            "capacity": (
                f"{self._format_notification_number(capacity, language, decimals=2, trim=True)} kWh"
                if isinstance(capacity, int | float)
                else "—"
            ),
            "name": str(threshold.get("name") or "") if threshold else "",
            "threshold": "",
        }
        if threshold is not None and isinstance(threshold.get("soc"), int | float):
            variables["threshold"] = self._format_notification_number(
                threshold["soc"], language, decimals=1, trim=True
            )
        return variables

    async def _async_call_configured_notify(
        self, full_payload: dict[str, Any], minimal_payload: dict[str, Any]
    ) -> None:
        service = self.notify_service
        if not self.hass.services.has_service("notify", service):
            _LOGGER.warning(
                "Notify service notify.%s is not available; notification skipped", service
            )
            return
        try:
            await self.hass.services.async_call("notify", service, full_payload, blocking=True)
            return
        except Exception as err:  # noqa: BLE001 - notifications must never stop detection
            if full_payload == minimal_payload:
                _LOGGER.error(
                    "Notify service notify.%s failed (%s); notification skipped",
                    service,
                    type(err).__name__,
                )
                return
            _LOGGER.warning(
                "Notify service notify.%s rejected optional fields (%s); retrying minimal payload",
                service,
                type(err).__name__,
            )
        try:
            await self.hass.services.async_call("notify", service, minimal_payload, blocking=True)
        except Exception as err:  # noqa: BLE001 - notifications must never stop detection
            _LOGGER.error(
                "Notify service notify.%s failed on fallback (%s); notification skipped",
                service,
                type(err).__name__,
            )

    async def _async_notify_configured(
        self,
        section: str,
        *,
        event: dict[str, Any] | None = None,
        duration_seconds: float | int | None = None,
        threshold: dict[str, Any] | None = None,
    ) -> None:
        if self.notification_settings is None or not self.notify_service:
            return
        if section == "soc":
            if threshold is None or not threshold.get("enabled"):
                return
            config = threshold
        else:
            config = self.notification_settings.get(section)
            if not isinstance(config, dict) or not config.get("enabled"):
                return
        variables = self._notification_variables(
            event=event, duration_seconds=duration_seconds, threshold=threshold
        )
        full, minimal = build_configured_payload(config, variables, self.notify_service)
        await self._async_call_configured_notify(full, minimal)

    def _start_ticker(self) -> None:
        if self._stopped or self._tick_active:
            return
        self._tick_active = True
        self._schedule_tick()

    def _schedule_tick(self) -> None:
        if self._tick_unsub is not None:
            self._tick_unsub()
            self._tick_unsub = None

        @callback
        def _tick(_now: datetime) -> None:
            self._tick_unsub = None
            if self._stopped or not self._tick_active or not self.ongoing:
                self._tick_active = False
                return
            self._notify_listeners()
            self._schedule_tick()

        self._tick_unsub = async_call_later(self.hass, TICK_INTERVAL, _tick)

    def _stop_ticker(self) -> None:
        self._tick_active = False
        if self._tick_unsub is not None:
            self._tick_unsub()
            self._tick_unsub = None

    def _schedule_midnight(self) -> None:
        now = self._now()
        tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        delay = max(0.5, (tomorrow - now).total_seconds() + 0.5)

        def _midnight(_now: datetime) -> None:
            if self._stopped:
                return
            self._notify_listeners()
            self._schedule_midnight()

        self._schedule_timer("midnight", delay, lambda: _midnight(self._now()))

    # ------------------------------------------------------------------
    # State machine
    # ------------------------------------------------------------------
    @callback
    def _handle_state_event(self, event: Event[Event]) -> None:
        data = event.data
        entity_id: str | None = data.get("entity_id")
        new_state: State | None = data.get("new_state")
        old_state: State | None = data.get("old_state")
        if entity_id == self.backup_entity:
            self._handle_backup_change(old_state, new_state)
            self._notify_listeners()
            return
        if entity_id != self.grid_entity:
            return
        old_value = _state_value(old_state)
        new_value = _state_value(new_state)
        if old_value == new_value:
            self._notify_listeners()
            return
        self.hass.async_create_task(
            self._async_handle_grid_transition(old_value, new_value, new_state)
        )

    def _cancel_start_flow(self) -> None:
        self._cancel_timer("start_confirm")
        self._cancel_timer("backup_timeout")
        self._start_stage = "idle"
        self._start_origin = None
        self._start_source = None
        self._pending_start_ts = None
        self._backup_event = None

    def _cancel_end_flow(self) -> None:
        self._cancel_timer("end_confirm")
        self._end_pending = None

    async def _async_handle_grid_transition(
        self, old_value: str | None, new_value: str | None, new_state: State | None
    ) -> None:
        if new_value != GRID_STATE_OFF and self._start_stage != "idle":
            self._cancel_start_flow()
        if new_value != GRID_STATE_ON and self._end_pending is not None:
            self._cancel_end_flow()

        if new_value == GRID_STATE_OFF and (
            old_value == GRID_STATE_ON or old_value in UNKNOWN_ORIGINS
        ):
            if new_state is None:
                new_state = self.hass.states.get(self.grid_entity)
            if new_state is not None:
                await self._async_handle_grid_off(old_value, new_state)
        elif new_value == GRID_STATE_ON and (
            old_value == GRID_STATE_OFF or old_value in UNKNOWN_ORIGINS
        ):
            if new_state is None:
                new_state = self.hass.states.get(self.grid_entity)
            if new_state is not None:
                self._handle_grid_on(old_value, new_state)
        self._notify_listeners()

    async def _async_handle_grid_off(self, origin: str | None, new_state: State) -> None:
        recovered = origin in UNKNOWN_ORIGINS
        self._cancel_start_flow()
        self._start_origin = origin
        self._start_source = "recovered" if recovered else "live"
        self._pending_start_ts = new_state.last_changed or self._now()
        self._start_stage = "confirming"
        self._schedule_timer("start_confirm", START_CONFIRM_DELAY, self._start_confirm_fired)

        if origin == GRID_STATE_ON or not self.ongoing:
            off_ts = self._pending_start_ts
            self._fire(
                EVENT_POWER_LOST,
                {"entity_id": self.grid_entity, "at": to_iso(self._floor_local(off_ts))},
            )
            if self.notification_settings is None:
                await self._async_notify("power_lost", time=format_clock(off_ts, self.tz))

    def _start_confirm_fired(self) -> None:
        self.hass.async_create_task(self._async_start_confirm())

    async def _async_start_confirm(self) -> None:
        if self._stopped or self._start_stage != "confirming":
            return
        if self._grid_state_value() != GRID_STATE_OFF:
            self._cancel_start_flow()
            return
        if self.ongoing:
            self._cancel_start_flow()
            return
        if not self.backup_entity or self.backup_active() is True:
            await self._async_record_start()
            return
        self._start_stage = "waiting_backup"
        self._backup_event = asyncio.Event()
        self._schedule_timer("backup_timeout", BACKUP_CONFIRM_TIMEOUT, self._backup_timeout_fired)

    def _backup_timeout_fired(self) -> None:
        if self._start_stage == "waiting_backup":
            self._cancel_start_flow()

    def _handle_backup_change(self, old_state: State | None, new_state: State | None) -> None:
        del old_state
        if self._start_stage != "waiting_backup":
            return
        if _state_value(new_state) == GRID_STATE_ON:
            if self._backup_event is not None:
                self._backup_event.set()
            self.hass.async_create_task(self._async_backup_ready())

    async def _async_backup_ready(self) -> None:
        if self._stopped or self._start_stage != "waiting_backup":
            return
        if self._grid_state_value() != GRID_STATE_OFF:
            self._cancel_start_flow()
            return
        if self.backup_active() is not True:
            return
        await self._async_record_start()

    async def _async_record_start(self) -> None:
        if self.ongoing:
            self._cancel_start_flow()
            return
        raw_start = self._pending_start_ts or self._now()
        source = self._start_source or "live"
        if source not in START_SOURCES:
            source = "live"
        started = self._floor_local(raw_start)
        self._cancel_start_flow()
        async with self._lock:
            if self.ongoing:
                return
            event = make_event(started, source)
            self.events.append(event)
            await self._async_save()
        if self.notification_settings is not None:
            await self._async_begin_soc_cycle(str(event["id"]))
        self._start_ticker()
        self._fire(EVENT_OUTAGE_STARTED, {"event": dict(event)})
        self._notify_listeners()
        if self.notification_settings is not None:
            await self._async_notify_configured("outage", event=event)

    def _handle_grid_on(self, origin: str | None, new_state: State) -> None:
        recovered = origin in UNKNOWN_ORIGINS
        on_ts = new_state.last_changed or self._now()
        self._end_pending = {
            "origin": origin,
            "source": "recovered" if recovered else "live",
            "on_ts": on_ts,
        }
        self._schedule_timer("end_confirm", END_CONFIRM_DELAY, self._end_confirm_fired)

    def _end_confirm_fired(self) -> None:
        self.hass.async_create_task(self._async_end_confirm())

    async def _async_end_confirm(self) -> None:
        pending = self._end_pending
        self._end_pending = None
        if self._stopped or pending is None:
            return
        if self._grid_state_value() != GRID_STATE_ON:
            return
        on_ts: datetime = pending["on_ts"]
        if self.ongoing:
            async with self._lock:
                await self._async_close_event(
                    on_ts,
                    pending["source"],
                    notification="power_restored",
                )
        elif pending["origin"] == GRID_STATE_OFF:
            confirmed = self._now()
            self._fire(
                EVENT_POWER_RESTORED,
                {
                    "recorded": False,
                    "at": to_iso(self._floor_local(on_ts)),
                },
            )
            if self.notification_settings is None:
                await self._async_notify(
                    "power_restored_short",
                    time=format_clock(on_ts, self.tz) or format_clock(confirmed, self.tz),
                )
        self._notify_listeners()

    async def _async_close_event(
        self, ended_raw: datetime, end_source: str, notification: str | None = None
    ) -> dict[str, Any] | None:
        if end_source not in END_SOURCES:
            end_source = "live"
        ended = self._floor_local(ended_raw)
        pending = open_events(self._valid_events())
        if not pending:
            self._stop_ticker()
            return None
        pending.sort(key=lambda item: parse_ts(item.get("start"), self.tz, self._now()))
        event = pending[0]
        if len(pending) > 1:
            _LOGGER.warning("Multiple open outage events (%s); closing the oldest", len(pending))
        finish_event(event, ended, end_source, tz=self.tz)
        await self._async_save()
        if self.notification_settings is not None:
            await self._async_end_soc_cycle()
        if not self.ongoing:
            self._stop_ticker()
        self._fire(
            EVENT_OUTAGE_FINISHED,
            {
                "event": dict(event),
                "duration_seconds": event.get("duration_seconds"),
                "duration_hms": event.get("duration_hms"),
            },
        )
        if notification:
            start_dt = parse_ts(event.get("start"), self.tz, self._now())
            duration = int(event.get("duration_seconds") or 0)
            self._fire(
                EVENT_POWER_RESTORED,
                {
                    "recorded": True,
                    "at": to_iso(ended),
                    "event": dict(event),
                },
            )
            if self.notification_settings is not None:
                if notification in ("power_restored", "power_restored_startup"):
                    await self._async_notify_configured(
                        "restore",
                        event=event,
                        duration_seconds=duration,
                    )
            else:
                await self._async_notify(
                    notification,
                    start=format_clock(start_dt, self.tz),
                    end=format_clock(ended, self.tz),
                    duration=format_duration_notification(duration, self.notification_language()),
                )
        self._notify_listeners()
        return event

    # ------------------------------------------------------------------
    # Service handlers
    # ------------------------------------------------------------------
    async def async_manual_start(
        self, started: datetime, source: str, note: str = ""
    ) -> dict[str, Any]:
        started_local = self._floor_local(started)
        async with self._lock:
            pending = open_events(self._valid_events())
            if pending:
                pending.sort(key=lambda item: parse_ts(item.get("start"), self.tz, self._now()))
                return {
                    "ok": True,
                    "action": "noop",
                    "reason": "already_open",
                    "event": dict(pending[0]),
                }
            event = make_event(started_local, source, note)
            self.events.append(event)
            await self._async_save()
        if self.notification_settings is not None:
            await self._async_begin_soc_cycle(str(event["id"]))
        self._start_ticker()
        self._fire(EVENT_OUTAGE_STARTED, {"event": dict(event)})
        self._notify_listeners()
        return {"ok": True, "action": "started", "event": dict(event)}

    async def async_manual_end(
        self, ended: datetime, source: str, note: str | None = None
    ) -> dict[str, Any]:
        ended_local = self._floor_local(ended)
        async with self._lock:
            pending = open_events(self._valid_events())
            if not pending:
                return {"ok": True, "action": "noop", "reason": "no_open_event"}
            pending.sort(key=lambda item: parse_ts(item.get("start"), self.tz, self._now()))
            event = pending[0]
            finish_event(event, ended_local, source, note=note, tz=self.tz)
            warning = (
                f"multiple_open_events={len(pending)}; closed oldest" if len(pending) > 1 else None
            )
            await self._async_save()
            if self.notification_settings is not None:
                await self._async_end_soc_cycle()
            if not self.ongoing:
                self._stop_ticker()
            result: dict[str, Any] = {
                "ok": True,
                "action": "finished",
                "event": dict(event),
            }
            if warning:
                result["warning"] = warning
        self._fire(
            EVENT_OUTAGE_FINISHED,
            {
                "event": dict(event),
                "duration_seconds": event.get("duration_seconds"),
                "duration_hms": event.get("duration_hms"),
            },
        )
        self._notify_listeners()
        return result

    async def async_import_events(self, records: list[Any]) -> dict[str, Any]:
        now = self._now()
        existing_ids: set[str] = set()
        existing_starts: set[int] = set()
        for event in self._valid_events():
            if event.get("id"):
                existing_ids.add(str(event.get("id")))
            try:
                start = parse_ts(event.get("start"), self.tz, now)
            except (TypeError, ValueError, OverflowError):
                continue
            existing_starts.add(int(start.timestamp()))
        imported: list[dict[str, Any]] = []
        skipped_duplicates = 0
        skipped_invalid = 0
        errors: list[str] = []
        for index, record in enumerate(records):
            try:
                event = normalize_import_event(record, self.tz, now)
            except ValueError as err:
                skipped_invalid += 1
                if len(errors) < 20:
                    errors.append(f"#{index}: {err}")
                continue
            start_epoch = int(parse_ts(event["start"], self.tz, now).timestamp())
            if event["id"] in existing_ids or start_epoch in existing_starts:
                skipped_duplicates += 1
                continue
            existing_ids.add(event["id"])
            existing_starts.add(start_epoch)
            imported.append(event)
        async with self._lock:
            if imported:
                self.events.extend(imported)
                await self._async_save()
                if self.ongoing:
                    self._start_ticker()
        result = {
            "ok": True,
            "imported": len(imported),
            "skipped_duplicates": skipped_duplicates,
            "skipped_invalid": skipped_invalid,
            "total_events": len(self.events),
            "ongoing": self.ongoing,
        }
        if errors:
            result["errors"] = errors
        if imported:
            self._fire(EVENT_IMPORT_COMPLETED, dict(result))
        if self.notification_settings is not None and self._soc_cycle_id is None and self.ongoing:
            ongoing = self._ongoing_event()
            if ongoing is not None and ongoing.get("id"):
                await self._async_begin_soc_cycle(str(ongoing["id"]))
        self._notify_listeners()
        return result

    def export_payload(self) -> dict[str, Any]:
        return {
            "events": [dict(event) for event in self._valid_events()],
            "stats": self.stats(),
            "config": {
                "grid_entity": self.grid_entity,
                "backup_entity": self.backup_entity,
                "notify_service": self.notify_service or None,
                "battery_runtime": self.battery_runtime(),
            },
        }
