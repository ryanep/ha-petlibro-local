"""Time entities for Petlibro Local."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_LIGHT_END, CONF_LIGHT_START
from .coordinator import PetlibroMqttManager
from .entity import PetlibroEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up light schedule times."""
    manager: PetlibroMqttManager = entry.runtime_data
    async_add_entities(
        [
            PetlibroLightTime(manager, CONF_LIGHT_START),
            PetlibroLightTime(manager, CONF_LIGHT_END),
        ]
    )


class PetlibroLightTime(PetlibroEntity, TimeEntity):
    """Configure one end of the local light schedule."""

    _attr_entity_category = EntityCategory.CONFIG


    def __init__(
        self, manager: PetlibroMqttManager, option: str
    ) -> None:
        super().__init__(manager, option)
        self.option = option

    @property
    def native_value(self) -> time:
        """Return the configured local time."""
        value = (
            self.manager.light_start
            if self.option == CONF_LIGHT_START
            else self.manager.light_end
        )
        hour, minute = (int(part) for part in value.split(":"))
        return time(hour=hour, minute=minute)

    async def async_set_value(self, value: time) -> None:
        """Set and persist the local schedule time."""
        await self.manager.async_set_light_time(self.option, value.strftime("%H:%M"))
