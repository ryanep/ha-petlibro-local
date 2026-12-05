"""MQTT protocol handling for a local PLWF106 fountain."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, timedelta
import json
import logging
import math
import time
from typing import Any, TypedDict

from homeassistant.components import mqtt
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .calibration import calibrated_volume, valid_weight
from .const import (
    CONF_CLEANING_INTERVAL, CONF_DEVICE_ID, CONF_FILTER_LIFESPAN,
    CONF_LAST_CLEANED, CONF_LIGHT_END, CONF_LIGHT_START,
    DEFAULT_CLEANING_INTERVAL, DEFAULT_FILTER_LIFESPAN, DOMAIN, MODEL,
    CONF_EMPTY_WEIGHT, CONF_FULL_WEIGHT, RESERVOIR_CAPACITY_ML,
)


SENSITIVE_FIELDS = {"audioUrl", "memberId", "wifiPassword", "wifiSsid"}
ACK_COMMANDS = {"BINDING", "DEVICE_LOG_REPORT_EVENT", "DEVICE_START_EVENT"}
MIN_DRINK_GRAMS = 5
MAX_DRINK_GRAMS = 500
DRINK_DEDUP_SECONDS = 15
MAX_DRINK_HISTORY = 100
_LOGGER = logging.getLogger(__name__)


class DrinkEstimate(TypedDict):
    """Locally inferred drinking event."""

    timestamp: float
    grams: float


type PetlibroConfigEntry = ConfigEntry[PetlibroMqttManager]


class PetlibroMqttManager:
    """Maintain fountain state and its application-layer MQTT session."""

    def __init__(self, hass: HomeAssistant, entry: PetlibroConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.device_id: str = entry.data[CONF_DEVICE_ID]
        self.name: str = entry.data[CONF_NAME]
        self.state: dict[str, Any] = {}
        self.last_seen = 0.0
        self._last_reported_available: bool | None = None
        self._listeners: set[Callable[[], None]] = set()
        self._unsubscribe: Callable[[], None] | None = None
        self._cancel_timer: Callable[[], None] | None = None
        self._subscribed = asyncio.Event()
        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.{entry.entry_id}"
        )
        self._consumption_date = dt_util.now().date().isoformat()
        self._daily_consumption = 0.0
        self._yesterday_consumption: float | None = None
        self._last_drink = 0.0
        self._drinking_history: list[DrinkEstimate] = []
        self._weight_seen_at = 0.0
        self._consumption_flushed = False

    @property
    def topic_root(self) -> str:
        """Return this fountain's device topic root."""
        return f"dl/{MODEL}/{self.device_id}/device"

    @property
    def available(self) -> bool:
        """Return whether telemetry was received recently."""
        return self.last_seen > 0 and time.time() - self.last_seen < 180

    @property
    def filter_lifespan(self) -> int:
        """Return the locally configured filter replacement interval in days."""
        return int(self.entry.options.get(CONF_FILTER_LIFESPAN, DEFAULT_FILTER_LIFESPAN))

    @property
    def cleaning_interval(self) -> int:
        """Return the locally configured cleaning interval in days."""
        return int(self.entry.options.get(CONF_CLEANING_INTERVAL, DEFAULT_CLEANING_INTERVAL))

    @property
    def last_cleaned(self) -> float | None:
        """Return the recorded cleaning time, if one has been recorded."""
        value = self.entry.options.get(CONF_LAST_CLEANED)
        return float(value) if isinstance(value, int | float) else None

    @property
    def cleaning_due(self) -> bool | None:
        """Return whether the local cleaning reminder is due."""
        last = self.last_cleaned
        return None if last is None else time.time() >= last + self.cleaning_interval * 86400

    @callback
    def mark_cleaned(self) -> None:
        """Record manual cleaning without sending a device command."""
        self.set_local_option(CONF_LAST_CLEANED, time.time())

    @callback
    def set_local_option(self, key: str, value: int | float) -> None:
        """Persist a local preference and notify entities."""
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, key: value}
        )
        self._notify()

    @property
    def calibration_range(self) -> tuple[float, float] | None:
        """Return the saved reference pair if calibration is complete."""
        empty = valid_weight(self.entry.options.get(CONF_EMPTY_WEIGHT))
        full = valid_weight(self.entry.options.get(CONF_FULL_WEIGHT))
        if empty is None or full is None or full <= empty:
            return None
        return empty, full

    @property
    def water_volume(self) -> float | None:
        """Return the estimated reservoir volume in millilitres."""
        weight = valid_weight(self.state.get("currentWeight"))
        if weight is None:
            return None
        if (references := self.calibration_range) is not None:
            return calibrated_volume(weight, *references)
        return weight

    @property
    def water_percentage(self) -> Any:
        """Use local calibration when both references are present."""
        if self.calibration_range is None:
            return self.state.get("weightPercent")
        volume = self.water_volume
        return None if volume is None else round(volume / RESERVOIR_CAPACITY_ML * 100, 1)

    @callback
    def calibrate_water(self, *, full: bool) -> None:
        """Capture a recent weight as an empty or full reference."""
        weight = valid_weight(self.state.get("currentWeight"))
        if (
            weight is None
            or not self.available
            or not self._weight_seen_at
            or time.time() - self._weight_seen_at > 120
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="calibration_reading_required"
            )
        options = dict(self.entry.options)
        if full:
            empty = valid_weight(options.get(CONF_EMPTY_WEIGHT))
            if empty is None or weight <= empty:
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="calibration_full_invalid"
                )
            options[CONF_FULL_WEIGHT] = weight
        else:
            options[CONF_EMPTY_WEIGHT] = weight
            options.pop(CONF_FULL_WEIGHT, None)
        self.hass.config_entries.async_update_entry(self.entry, options=options)
        self._notify()

    @callback
    def reset_water_calibration(self) -> None:
        """Remove both references and return to reported readings."""
        options = dict(self.entry.options)
        options.pop(CONF_EMPTY_WEIGHT, None)
        options.pop(CONF_FULL_WEIGHT, None)
        self.hass.config_entries.async_update_entry(self.entry, options=options)
        self._notify()

    async def async_setup(self) -> None:
        """Subscribe and request initial state."""
        stored = await self._store.async_load()
        if isinstance(stored, dict):
            self._restore_consumption(stored)
        if self._rollover_consumption():
            self._save_consumption()
        self._update_consumption_state()
        self.entry.async_on_unload(self.async_finish_consumption)

        if (
            not await mqtt.async_wait_for_mqtt_client(self.hass)
            or not mqtt.is_connected(self.hass)
        ):
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN,
                translation_key="mqtt_unavailable",
            )
        self.entry.async_on_unload(
            mqtt.async_subscribe_connection_status(self.hass, self._connection_changed)
        )
        self.entry.async_on_unload(
            mqtt.async_on_subscribe_done(
                self.hass,
                f"{self.topic_root}/+/post",
                0,
                self._subscription_ready,
            )
        )
        self._unsubscribe = await mqtt.async_subscribe(
            self.hass,
            f"{self.topic_root}/+/post",
            self._message_received,
            qos=0,
        )
        self._cancel_timer = async_track_time_interval(
            self.hass, self._availability_tick, timedelta(seconds=30)
        )
        try:
            async with asyncio.timeout(15):
                await self._subscribed.wait()
            _LOGGER.info("Subscribed to PLWF106 telemetry at %s", self.topic_root)
            await self._async_resynchronize()
        except (TimeoutError, HomeAssistantError) as error:
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN,
                translation_key="subscription_not_ready",
            ) from error

    @callback
    def _connection_changed(self, connected: bool) -> None:
        """Clear stale availability and weight baselines on broker disconnect."""
        if not connected:
            self.last_seen = 0.0
            self._weight_seen_at = 0.0
            self._notify()

    @callback
    def _subscription_ready(self) -> None:
        """Handle initial subscription and later MQTT resubscriptions."""
        if not self._subscribed.is_set():
            self._subscribed.set()
            return
        self.entry.async_create_task(
            self.hass,
            self._async_resynchronize(),
            "resynchronize Petlibro after MQTT reconnect",
        )

    @callback
    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Register an entity state listener."""
        self._listeners.add(listener)

        def remove_listener() -> None:
            self._listeners.discard(listener)

        return remove_listener

    @callback
    def _notify(self) -> None:
        available = self.available
        if available != self._last_reported_available:
            if not available:
                _LOGGER.info("%s is unavailable", self.name)
            elif self._last_reported_available is False:
                _LOGGER.info("%s is available again", self.name)
            self._last_reported_available = available
        self.async_update_device_versions()
        for listener in self._listeners:
            listener()

    @callback
    def async_update_device_versions(self) -> None:
        """Update the registry from reported version fields when available."""
        software = self.state.get("softwareVersion")
        hardware = self.state.get("hardwareVersion")
        software = software.strip() if isinstance(software, str) else None
        hardware = hardware.strip() if isinstance(hardware, str) else None
        if not software and not hardware:
            return
        registry = dr.async_get(self.hass)
        device = registry.async_get_device_by_identifier(
            (DOMAIN, self.device_id), self.entry.entry_id
        )
        if device is None:
            return
        registry.async_update_device(
            device.id,
            sw_version=software or device.sw_version,
            hw_version=hardware or device.hw_version,
        )

    @callback
    def _availability_tick(self, now: Any) -> None:
        if self._rollover_consumption():
            self._save_consumption()
        self._update_consumption_state()
        self._notify()

    @callback
    def _message_received(self, message: Any) -> None:
        """Process telemetry and answer required device events."""
        try:
            payload = json.loads(message.payload)
        except (TypeError, UnicodeDecodeError, json.JSONDecodeError):
            return
        if not isinstance(payload, dict):
            return

        update = payload.get("data", payload)
        if not isinstance(update, dict):
            update = payload
        update = dict(update)

        samples = update.get("content")
        if isinstance(samples, list):
            latest = next(
                (
                    sample
                    for sample in reversed(samples)
                    if isinstance(sample, dict) and "weight" in sample
                ),
                None,
            )
            if latest is not None:
                update["currentWeight"] = latest["weight"]
                if "weightPercent" in latest:
                    update["weightPercent"] = latest["weightPercent"]

        update = {
            key: value
            for key, value in update.items()
            if key not in SENSITIVE_FIELDS and key not in {"content", "logs"}
        }
        previous_weight = self.state.get("currentWeight")
        current_weight = update.get("currentWeight")
        if payload.get("cmd") == "WATER_CAP_EVENT":
            self._record_drink(previous_weight, current_weight)
        if isinstance(current_weight, int | float):
            self._weight_seen_at = time.time()

        was_available = self.available
        self.state.update(update)
        self.state["lastCommand"] = payload.get("cmd")
        self.last_seen = time.time()

        command = payload.get("cmd")
        response_topic = message.topic.removesuffix("/post") + "/sub"
        if command in ACK_COMMANDS:
            self.entry.async_create_task(
                self.hass,
                self._async_publish(
                    response_topic,
                    {
                        "cmd": command,
                        "ts": self._timestamp(),
                        "msgId": payload.get("msgId", ""),
                        "code": 0,
                    },
                    qos=0,
                ),
                f"acknowledge Petlibro {command}",
            )
        elif command == "NTP":
            self.entry.async_create_task(
                self.hass,
                self._async_publish(response_topic, self._ntp_payload(), qos=0),
                "answer Petlibro NTP request",
            )

        if not was_available or command in {"BINDING", "DEVICE_START_EVENT"}:
            self.entry.async_create_task(
                self.hass,
                self._async_resynchronize(),
                "resynchronize Petlibro fountain",
            )

        self._notify()

    async def async_set_attributes(self, values: dict[str, Any]) -> None:
        """Publish an attribute update."""
        timestamp = self._timestamp()
        await self._async_publish(
            f"{self.topic_root}/service/sub",
            {
                "cmd": "ATTR_SET_SERVICE",
                "ts": timestamp,
                "msgId": f"{self.device_id}_{timestamp}",
                **values,
            },
            qos=1,
        )

    @property
    def light_start(self) -> str:
        """Return the configured local light start time."""
        return str(
            self.state.get("lightingStartTime")
            or self.entry.options.get(CONF_LIGHT_START)
            or "08:00"
        )

    @property
    def light_end(self) -> str:
        """Return the configured local light end time."""
        return str(
            self.state.get("lightingEndTime")
            or self.entry.options.get(CONF_LIGHT_END)
            or "20:00"
        )

    async def async_set_light_time(self, option: str, value: str) -> None:
        """Persist one schedule time and push the complete device bundle."""
        state_key = (
            "lightingStartTime"
            if option == CONF_LIGHT_START
            else "lightingEndTime"
        )
        start = value if option == CONF_LIGHT_START else self.light_start
        end = value if option == CONF_LIGHT_END else self.light_end
        await self._async_publish_light_schedule(
            int(self.state.get("lightAgingType", 2)), start, end
        )

        self.state[state_key] = value
        options = dict(self.entry.options)
        options[option] = value
        self.hass.config_entries.async_update_entry(self.entry, options=options)
        self._notify()

    async def async_set_light_schedule_enabled(self, enabled: bool) -> None:
        """Enable or disable the light schedule with all required fields."""
        mode = 2 if enabled else 1
        await self._async_publish_light_schedule(mode)
        self.state["lightAgingType"] = mode
        self._notify()

    async def _async_publish_light_schedule(
        self, mode: int, start: str | None = None, end: str | None = None
    ) -> None:
        start = start or self.light_start
        end = end or self.light_end
        await self.async_set_attributes(
            {
                "lightingStartTime": start,
                "lightingStartTimeUtc": self._local_hhmm_to_utc(start),
                "lightingEndTime": end,
                "lightingEndTimeUtc": self._local_hhmm_to_utc(end),
                "lightingTimes": self._minutes_between(start, end),
                "lightAgingType": mode,
            }
        )

    async def async_poll(self) -> None:
        """Request all current fountain attributes."""
        timestamp = self._timestamp()
        await self._async_publish(
            f"{self.topic_root}/service/sub",
            {
                "cmd": "ATTR_GET_SERVICE",
                "ts": timestamp,
                "msgId": f"{self.device_id}_{timestamp}",
            },
            qos=1,
        )

    async def async_sync_time(self) -> None:
        """Proactively synchronize the fountain clock."""
        await self._async_publish(
            f"{self.topic_root}/service/sub", self._ntp_payload(), qos=1
        )

    def _record_drink(self, previous: Any, current: Any) -> None:
        """Record a plausible drinking-related weight drop."""
        if (
            not isinstance(previous, int | float)
            or not isinstance(current, int | float)
            or isinstance(previous, bool)
            or isinstance(current, bool)
            or previous < 0
            or current < 0
        ):
            return
        drop = float(previous) - float(current)
        now = time.time()
        if (
            not self._weight_seen_at
            or now - self._weight_seen_at > 120
            or not math.isfinite(drop)
            or drop < MIN_DRINK_GRAMS
            or drop > MAX_DRINK_GRAMS
            or now - self._last_drink < DRINK_DEDUP_SECONDS
        ):
            return

        self._rollover_consumption()
        self._daily_consumption += drop
        self._last_drink = now
        self._drinking_history.append({"timestamp": now, "grams": round(drop, 1)})
        del self._drinking_history[:-MAX_DRINK_HISTORY]
        self._update_consumption_state()
        self._save_consumption()
        _LOGGER.info("Detected %.0f g drink for %s", drop, self.device_id)

    def _rollover_consumption(self) -> bool:
        """Reset the running total at the local calendar-day boundary."""
        local_date = dt_util.now().date()
        today = local_date.isoformat()
        if self._consumption_date == today:
            return False
        self._yesterday_consumption = (
            self._daily_consumption
            if self._consumption_date == (local_date - timedelta(days=1)).isoformat()
            else None
        )
        self._consumption_date = today
        self._daily_consumption = 0
        return True

    def _update_consumption_state(self) -> None:
        self.state["dailyConsumption"] = round(self._daily_consumption, 1)
        self.state["yesterdayConsumption"] = (
            round(self._yesterday_consumption, 1)
            if self._yesterday_consumption is not None
            else None
        )
        self.state["lastDrink"] = self._last_drink or None

    def _save_consumption(self) -> None:
        self._store.async_delay_save(self._consumption_snapshot, 1)

    async def async_finish_consumption(self) -> None:
        """Stop incoming consumption updates and persist pending estimates."""
        if self._consumption_flushed:
            return
        if self._cancel_timer is not None:
            self._cancel_timer()
            self._cancel_timer = None
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None
        await self._store.async_save(self._consumption_snapshot())
        self._consumption_flushed = True

    @property
    def drinking_history(self) -> list[DrinkEstimate]:
        """Return a copy of the retained estimates."""
        return [event.copy() for event in self._drinking_history]

    def _consumption_snapshot(self) -> dict[str, Any]:
        return {
            "consumption_date": self._consumption_date,
            "daily_consumption": self._daily_consumption,
            "yesterday_consumption": self._yesterday_consumption,
            "last_drink": self._last_drink,
            "drinking_history": self.drinking_history,
        }

    def _restore_consumption(self, stored: dict[str, Any]) -> None:
        """Restore current and older storage formats."""
        self._consumption_date = str(
            stored.get("consumption_date", self._consumption_date)
        )
        self._daily_consumption = float(stored.get("daily_consumption", 0))
        yesterday = stored.get("yesterday_consumption")
        self._yesterday_consumption = (
            float(yesterday) if isinstance(yesterday, int | float) else None
        )
        self._last_drink = float(stored.get("last_drink", 0))
        history = stored.get("drinking_history", [])
        if isinstance(history, list):
            self._drinking_history = [
                {"timestamp": float(event["timestamp"]), "grams": float(event["grams"])}
                for event in history[-MAX_DRINK_HISTORY:]
                if isinstance(event, dict)
                and isinstance(event.get("timestamp"), int | float)
                and isinstance(event.get("grams"), int | float)
                and math.isfinite(event["timestamp"])
                and math.isfinite(event["grams"])
            ]
        self._update_consumption_state()

    async def _async_resynchronize(self) -> None:
        """Refresh time and attributes after the fountain appears."""
        await self.async_sync_time()
        await self.async_poll()

    def _ntp_payload(self) -> dict[str, Any]:
        offset = dt_util.now().utcoffset()
        timezone = int(offset.total_seconds() / 3600) if offset is not None else 0
        return {
            "cmd": "NTP",
            "ts": self._timestamp(),
            "code": 0,
            "calibrationTag": True,
            "timezone": timezone,
        }

    async def _async_publish(
        self, topic: str, payload: dict[str, Any], qos: int
    ) -> None:
        await mqtt.async_publish(
            self.hass, topic, json.dumps(payload), qos=qos, retain=False
        )

    @staticmethod
    def _timestamp() -> int:
        return int(time.time() * 1000)

    @staticmethod
    def _local_hhmm_to_utc(value: str) -> str:
        hour, minute = (int(part) for part in value.split(":"))
        local = dt_util.now().replace(hour=hour, minute=minute, second=0, microsecond=0)
        return local.astimezone(UTC).strftime("%H:%M")

    @staticmethod
    def _minutes_between(start: str, end: str) -> int:
        start_hour, start_minute = (int(part) for part in start.split(":"))
        end_hour, end_minute = (int(part) for part in end.split(":"))
        return (
            end_hour * 60 + end_minute - start_hour * 60 - start_minute
        ) % 1440
