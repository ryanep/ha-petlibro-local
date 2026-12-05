"""Sensor entities for Petlibro Local."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
import math
import time
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PetlibroMqttManager
from .entity import PetlibroEntity


@dataclass(frozen=True, kw_only=True)
class PetlibroSensorDescription(SensorEntityDescription):
    """Describe a state field exposed as a sensor."""

    value_fn: Callable[[dict[str, Any]], Any]


def filter_replacement(state: dict[str, Any]) -> datetime | None:
    """Convert the device's millisecond timestamp to a datetime."""
    timestamp = state.get("filterNextReplacementTimestamp")
    if not isinstance(timestamp, int | float) or timestamp <= 0:
        return None
    return datetime.fromtimestamp(timestamp / 1000, tz=UTC)


def filter_days_remaining(state: dict[str, Any]) -> int | None:
    """Return whole days until the next filter replacement."""
    timestamp = state.get("filterNextReplacementTimestamp")
    if not isinstance(timestamp, int | float) or timestamp <= 0:
        return None
    return max(0, math.ceil((timestamp / 1000 - time.time()) / 86400))


def last_drink(state: dict[str, Any]) -> datetime | None:
    """Convert the locally recorded drink time to a datetime."""
    timestamp = state.get("lastDrink")
    if not isinstance(timestamp, int | float) or timestamp <= 0:
        return None
    return datetime.fromtimestamp(timestamp, tz=UTC)

def water_volume(state: dict[str, Any]) -> float | None:
    """Estimate volume using approximately one gram of water per millilitre."""
    weight = state.get("currentWeight")
    if type(weight) not in (float, int) or not math.isfinite(weight) or weight < 0:
        return None
    return float(weight)


SENSORS = (
    PetlibroSensorDescription(
        key="water_weight",
        name="Water weight",
        value_fn=lambda state: state.get("currentWeight"),
        native_unit_of_measurement="g",
        device_class=SensorDeviceClass.WEIGHT,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water",
    ),
    PetlibroSensorDescription(
        key="water_volume",
        name="Estimated water volume",
        value_fn=water_volume,
        native_unit_of_measurement=UnitOfVolume.MILLILITERS,
        device_class=SensorDeviceClass.VOLUME,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    PetlibroSensorDescription(
        key="water_percentage",
        name="Water percentage",
        value_fn=lambda state: state.get("weightPercent"),
        native_unit_of_measurement="%",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water-percent",
    ),
    PetlibroSensorDescription(
        key="wifi_signal",
        name="Wi-Fi signal",
        value_fn=lambda state: state.get("rssi"),
        native_unit_of_measurement="dBm",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
    ),
    PetlibroSensorDescription(
        key="filter_replacement",
        name="Filter replacement",
        value_fn=filter_replacement,
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:filter-clock",
    ),
    PetlibroSensorDescription(
        key="filter_days_remaining",
        name="Filter days remaining",
        value_fn=filter_days_remaining,
        native_unit_of_measurement="d",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:calendar-clock",
    ),
    PetlibroSensorDescription(
        key="daily_consumption",
        name="Water consumed today",
        value_fn=lambda state: state.get("dailyConsumption"),
        native_unit_of_measurement="g",
        device_class=SensorDeviceClass.WEIGHT,
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:cup-water",
    ),
    PetlibroSensorDescription(
        key="yesterday_consumption",
        name="Water consumed yesterday",
        value_fn=lambda state: state.get("yesterdayConsumption"),
        native_unit_of_measurement="g",
        device_class=SensorDeviceClass.WEIGHT,
        icon="mdi:cup-water",
    ),
    PetlibroSensorDescription(
        key="last_drink",
        name="Last drink",
        value_fn=last_drink,
        device_class=SensorDeviceClass.TIMESTAMP,
        icon="mdi:water-check",
    ),
    PetlibroSensorDescription(
        key="firmware",
        name="Firmware",
        value_fn=lambda state: state.get("softwareVersion"),
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:chip",
    ),
    PetlibroSensorDescription(
        key="hardware",
        name="Hardware",
        value_fn=lambda state: state.get("hardwareVersion"),
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:memory",
    ),
    PetlibroSensorDescription(
        key="last_event",
        name="Last event",
        value_fn=lambda state: state.get("lastCommand"),
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:message-badge-outline",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up fountain sensors."""
    manager: PetlibroMqttManager = entry.runtime_data
    async_add_entities(
        [PetlibroSensor(manager, description) for description in SENSORS]
        + [PetlibroLastCleanedSensor(manager), PetlibroDrinkingHistorySensor(manager)]
    )


class PetlibroDrinkingHistorySensor(PetlibroEntity, SensorEntity):
    """Expose the latest retained estimated drinking events."""

    _attr_name = "Drinking history"
    _attr_entity_registry_enabled_default = False

    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, "drinking_history")

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> int:
        return len(self.manager.drinking_history)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"events": self.manager.drinking_history}


class PetlibroLastCleanedSensor(PetlibroEntity, SensorEntity):
    """Expose the most recent recorded manual cleaning."""

    _attr_name = "Last cleaned"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, "last_cleaned")

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> datetime | None:
        timestamp = self.manager.last_cleaned
        return None if timestamp is None else datetime.fromtimestamp(timestamp, tz=UTC)


class PetlibroSensor(PetlibroEntity, SensorEntity):
    """Expose one fountain state value."""

    entity_description: PetlibroSensorDescription

    def __init__(
        self, manager: PetlibroMqttManager, description: PetlibroSensorDescription
    ) -> None:
        super().__init__(manager, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Return the latest reported value."""
        return self.entity_description.value_fn(self.manager.state)
