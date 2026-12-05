"""Number entities for Petlibro Local."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import (
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PetlibroMqttManager
from .entity import PetlibroEntity


@dataclass(frozen=True, kw_only=True)
class PetlibroNumberDescription(NumberEntityDescription):
    """Describe an adjustable PLWF106 attribute."""

    state_key: str


NUMBERS = (
    PetlibroNumberDescription(
        key="flow_on_duration",
        name="Flow on duration",
        state_key="useWaterDuration",
        native_min_value=1,
        native_max_value=60,
        native_step=1,
        native_unit_of_measurement="min",
        mode=NumberMode.BOX,
        icon="mdi:timer-play-outline",
    ),
    PetlibroNumberDescription(
        key="flow_off_interval",
        name="Flow off interval",
        state_key="useWaterInterval",
        native_min_value=1,
        native_max_value=120,
        native_step=1,
        native_unit_of_measurement="min",
        mode=NumberMode.BOX,
        icon="mdi:timer-pause-outline",
    ),
    PetlibroNumberDescription(
        key="low_water_threshold",
        name="Low-water threshold",
        state_key="lowWater",
        native_min_value=0,
        native_max_value=5000,
        native_step=10,
        native_unit_of_measurement="g",
        mode=NumberMode.BOX,
        icon="mdi:water-alert-outline",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up fountain number entities."""
    manager: PetlibroMqttManager = entry.runtime_data
    async_add_entities(PetlibroNumber(manager, description) for description in NUMBERS)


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
