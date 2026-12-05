"""Binary sensor entities for Petlibro Local."""

from __future__ import annotations

import time

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PetlibroMqttManager
from .entity import PetlibroEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up fountain problem sensors."""
    manager: PetlibroMqttManager = entry.runtime_data
    async_add_entities(
        [PetlibroLowWaterSensor(manager), PetlibroFilterDueSensor(manager), PetlibroCleaningDueSensor(manager)]
    )


class PetlibroLowWaterSensor(PetlibroEntity, BinarySensorEntity):
    """Report whether water is below the configured threshold."""

    _attr_name = "Low water"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:water-alert"

    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, "low_water")

    @property
    def is_on(self) -> bool | None:
        """Return whether the reservoir is low."""
        weight = self.manager.state.get("currentWeight")
        threshold = self.manager.state.get("lowWater")
        if not isinstance(weight, int | float) or not isinstance(
            threshold, int | float
        ):
            return None
        return weight < threshold


class PetlibroFilterDueSensor(PetlibroEntity, BinarySensorEntity):
    """Report whether filter replacement is due within three days."""

    _attr_name = "Filter due"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:filter-alert"

    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, "filter_due")

    @property
    def is_on(self) -> bool | None:
        """Return whether the filter replacement date is near."""
        replacement = self.manager.state.get("filterNextReplacementTimestamp")
        if not isinstance(replacement, int | float) or replacement <= 0:
            return None
        return replacement <= (time.time() + 3 * 86400) * 1000


class PetlibroCleaningDueSensor(PetlibroEntity, BinarySensorEntity):
    """Report when the manual cleaning interval has elapsed."""

    _attr_name = "Cleaning due"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, "cleaning_due")

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool | None:
        return self.manager.cleaning_due
