"""Base entity for Petlibro Local."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, MODEL
from .coordinator import PetlibroMqttManager


class PetlibroEntity(Entity):
    """Base class for entities belonging to one fountain."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, manager: PetlibroMqttManager, key: str) -> None:
        self.manager = manager
        self._attr_unique_id = f"{manager.device_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, manager.device_id)},
            manufacturer="Petlibro",
            model="Dockstream 2 Smart Fountain",
            model_id=MODEL,
            name=manager.name,
        )

    @property
    def available(self) -> bool:
        """Return device availability."""
        return self.manager.available

    async def async_added_to_hass(self) -> None:
        """Subscribe to manager state changes."""
        self.async_on_remove(self.manager.add_listener(self.async_write_ha_state))
