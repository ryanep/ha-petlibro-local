"""Fixtures for the Petlibro Local integration."""

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.petlibro_local.const import DOMAIN
from custom_components.petlibro_local.coordinator import PetlibroMqttManager
from homeassistant.core import HomeAssistant


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    """Create a synthetic fountain entry."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Fountain",
        data={"name": "Fountain", "device_id": "test-fountain"},
        unique_id="test-fountain",
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def manager(hass: HomeAssistant, entry: MockConfigEntry) -> PetlibroMqttManager:
    """Create a manager without connecting to a device or broker."""
    return PetlibroMqttManager(hass, entry)
