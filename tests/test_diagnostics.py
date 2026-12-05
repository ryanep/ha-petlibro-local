"""Verify that diagnostics only include non-sensitive status."""

from pytest_homeassistant.common import MockConfigEntry

from custom_components.petlibro_local.coordinator import PetlibroMqttManager
from homeassistant.core import HomeAssistant


async def test_diagnostics(
    hass: HomeAssistant, entry: MockConfigEntry, manager: PetlibroMqttManager
) -> None:
    from custom_components.petlibro_local.diagnostics import async_get_config_entry_diagnostics

    assert await async_get_config_entry_diagnostics(hass, entry) == {
        "entry_state": "not_loaded", "telemetry": None,
    }
    entry.runtime_data = manager
    manager.state.update(currentWeight=100, wifiPassword="private", memberId="private")
    assert await async_get_config_entry_diagnostics(hass, entry) == {
        "entry_state": "not_loaded",
        "telemetry": {"available": False, "water_level_received": True},
    }
