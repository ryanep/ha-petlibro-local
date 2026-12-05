"""Switch entities for Petlibro Local."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PetlibroMqttManager
from .entity import PetlibroEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up fountain switches."""
    manager: PetlibroMqttManager = entry.runtime_data
    async_add_entities(
        [
            PetlibroPumpSwitch(manager),
            PetlibroLightSwitch(manager),
            PetlibroLightScheduleSwitch(manager),
            PetlibroFilterLedSwitch(manager),
        ]
    )


class PetlibroPumpSwitch(PetlibroEntity, SwitchEntity):
    """Control the fountain pump."""

    _attr_name = "Pump"
    _attr_icon = "mdi:water-pump"

    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, "pump")

    @property
    def is_on(self) -> bool | None:
        """Return whether the pump is running."""
        value = self.manager.state.get("waterStopSwitch")
        return None if value is None else value == 0

    async def async_turn_on(self, **kwargs: object) -> None:
        """Start the pump."""
        await self.manager.async_set_attributes({"waterStopSwitch": 0})

    async def async_turn_off(self, **kwargs: object) -> None:
        """Stop the pump."""
        await self.manager.async_set_attributes({"waterStopSwitch": 1})


class PetlibroLightSwitch(PetlibroEntity, SwitchEntity):
    """Control the fountain's main light."""

    _attr_name = "Light"
    _attr_icon = "mdi:lightbulb"

    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, "light")

    @property
    def is_on(self) -> bool | None:
        """Return whether the light is on."""
        value = self.manager.state.get("lightSwitch")
        return None if value is None else value == 1

    async def async_turn_on(self, **kwargs: object) -> None:
        """Turn on the main light."""
        await self.manager.async_set_attributes({"lightSwitch": 1})

    async def async_turn_off(self, **kwargs: object) -> None:
        """Turn off the main light."""
        await self.manager.async_set_attributes({"lightSwitch": 0})


class PetlibroFilterLedSwitch(PetlibroEntity, SwitchEntity):
    """Control the filter status indicator."""

    _attr_name = "Filter indicator"
    _attr_icon = "mdi:filter"

    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, "filter_indicator")

    @property
    def is_on(self) -> bool | None:
        """Return whether the filter indicator is enabled."""
        value = self.manager.state.get("filterLedSwitch")
        return None if value is None else bool(value)

    async def async_turn_on(self, **kwargs: object) -> None:
        """Enable the filter indicator."""
        await self.manager.async_set_attributes({"filterLedSwitch": 1})

    async def async_turn_off(self, **kwargs: object) -> None:
        """Disable the filter indicator."""
        await self.manager.async_set_attributes({"filterLedSwitch": 0})


class PetlibroLightScheduleSwitch(PetlibroEntity, SwitchEntity):
    """Enable the fountain's light schedule."""

    _attr_name = "Light schedule"
    _attr_icon = "mdi:lightbulb-clock"

    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, "light_schedule")

    @property
    def is_on(self) -> bool | None:
        """Return whether scheduled lighting is active."""
        value = self.manager.state.get("lightAgingType")
        return None if value is None else value == 2

    async def async_turn_on(self, **kwargs: object) -> None:
        """Enable scheduled lighting."""
        await self.manager.async_set_light_schedule_enabled(True)

    async def async_turn_off(self, **kwargs: object) -> None:
        """Disable scheduled lighting."""
        await self.manager.async_set_light_schedule_enabled(False)
