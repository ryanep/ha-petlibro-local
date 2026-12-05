"""Number entities for Petlibro Local."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import (
    NumberEntity,
    NumberEntityDescription,
    NumberDeviceClass,
    NumberMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PetlibroMqttManager
from .const import CONF_CLEANING_INTERVAL, CONF_FILTER_LIFESPAN
from .entity import PetlibroEntity

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class PetlibroNumberDescription(NumberEntityDescription):
    """Describe an adjustable PLWF106 attribute."""

    state_key: str


NUMBERS = (
    PetlibroNumberDescription(
        key="flow_on_duration",
        translation_key="flow_on_duration",
        device_class=NumberDeviceClass.DURATION,
        entity_category=EntityCategory.CONFIG,
        state_key="useWaterDuration",
        native_min_value=1,
        native_max_value=60,
        native_step=1,
        native_unit_of_measurement="min",
        mode=NumberMode.BOX,
    ),
    PetlibroNumberDescription(
        key="flow_off_interval",
        translation_key="flow_off_interval",
        device_class=NumberDeviceClass.DURATION,
        entity_category=EntityCategory.CONFIG,
        state_key="useWaterInterval",
        native_min_value=1,
        native_max_value=120,
        native_step=1,
        native_unit_of_measurement="min",
        mode=NumberMode.BOX,
    ),
    PetlibroNumberDescription(
        key="low_water_threshold",
        translation_key="low_water_threshold",
        device_class=NumberDeviceClass.WEIGHT,
        entity_category=EntityCategory.CONFIG,
        state_key="lowWater",
        native_min_value=0,
        native_max_value=5000,
        native_step=10,
        native_unit_of_measurement="g",
        mode=NumberMode.BOX,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up fountain number entities."""
    manager: PetlibroMqttManager = entry.runtime_data
    async_add_entities(
        [PetlibroNumber(manager, description) for description in NUMBERS]
        + [PetlibroFilterLifespan(manager), PetlibroCleaningInterval(manager)]
    )


class PetlibroMaintenanceInterval(PetlibroEntity, NumberEntity):
    """Configure a local maintenance interval."""
    _attr_native_min_value = 1
    _attr_native_max_value = 365
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.DAYS
    _attr_device_class = NumberDeviceClass.DURATION
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG

    @property
    def available(self) -> bool:
        return True


class PetlibroFilterLifespan(PetlibroMaintenanceInterval):
    """Configure the duration used for the next filter reset."""


    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, CONF_FILTER_LIFESPAN)

    @property
    def native_value(self) -> int:
        return self.manager.filter_lifespan

    async def async_set_native_value(self, value: float) -> None:
        self.manager.set_local_option(CONF_FILTER_LIFESPAN, int(value))


class PetlibroCleaningInterval(PetlibroMaintenanceInterval):
    """Configure the number of days between manual cleanings."""


    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, CONF_CLEANING_INTERVAL)

    @property
    def native_value(self) -> int:
        return self.manager.cleaning_interval

    async def async_set_native_value(self, value: float) -> None:
        self.manager.set_local_option(CONF_CLEANING_INTERVAL, int(value))


class PetlibroNumber(PetlibroEntity, NumberEntity):
    """Expose one adjustable numeric fountain attribute."""

    entity_description: PetlibroNumberDescription

    def __init__(
        self, manager: PetlibroMqttManager, description: PetlibroNumberDescription
    ) -> None:
        super().__init__(manager, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        """Return the current value."""
        value = self.manager.state.get(self.entity_description.state_key)
        return float(value) if isinstance(value, int | float) else None

    async def async_set_native_value(self, value: float) -> None:
        """Set the fountain attribute."""
        await self.manager.async_set_attributes(
            {self.entity_description.state_key: int(value)}
        )
