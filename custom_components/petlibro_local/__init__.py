"""Petlibro Local integration."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import PetlibroConfigEntry, PetlibroMqttManager


PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TIME,
]


async def async_setup_entry(hass: HomeAssistant, entry: PetlibroConfigEntry) -> bool:
    """Set up a configured PLWF106."""
    manager = PetlibroMqttManager(hass, entry)
    entry.runtime_data = manager
    await manager.async_setup()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    manager.async_update_device_versions()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PetlibroConfigEntry) -> bool:
    """Unload a configured PLWF106."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.async_finish_consumption()
    return True
