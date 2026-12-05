"""Select entities for Petlibro Local."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PetlibroMqttManager
from .entity import PetlibroEntity

PARALLEL_UPDATES = 1


FLOW_MODES = {
    "Continuous": 0,
    "Intermittent": 1,
    "Smart": 2,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up fountain selects."""
    manager: PetlibroMqttManager = entry.runtime_data
    async_add_entities([PetlibroFlowModeSelect(manager)])


class PetlibroFlowModeSelect(PetlibroEntity, SelectEntity):
    """Select the fountain's flow mode."""

    _attr_entity_category = EntityCategory.CONFIG

    _attr_options = list(FLOW_MODES)

    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, "flow_mode")

    @property
    def current_option(self) -> str | None:
        """Return the active flow mode."""
        value = self.manager.state.get("useWaterType")
        return next((name for name, mode in FLOW_MODES.items() if mode == value), None)

    async def async_select_option(self, option: str) -> None:
        """Set the flow mode."""
        await self.manager.async_set_attributes({"useWaterType": FLOW_MODES[option]})
