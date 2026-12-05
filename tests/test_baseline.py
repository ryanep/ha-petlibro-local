"""Verify the existing local entity and configuration behavior."""

from datetime import UTC, datetime
from unittest.mock import patch

import pytest

from custom_components.petlibro_local.binary_sensor import PetlibroLowWaterSensor
from custom_components.petlibro_local.const import DOMAIN
from custom_components.petlibro_local.coordinator import PetlibroMqttManager
from custom_components.petlibro_local.sensor import filter_replacement, last_drink
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType


@pytest.mark.parametrize("identifier", ["", " ", "a/b", "a+", "a#", "a\x00b"])
async def test_invalid_identifier(hass: HomeAssistant, identifier: str) -> None:
    """Reject invalid MQTT identifiers without configuring a device."""
    form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {"name": "Fountain", "device_id": identifier}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"device_id": "invalid_device_id"}


def test_water_state(manager: PetlibroMqttManager) -> None:
    """Distinguish missing water data from low or sufficient water."""
    sensor = PetlibroLowWaterSensor(manager)
    assert sensor.is_on is None
    manager.state.update(currentWeight=100, lowWater=200)
    assert sensor.is_on is True
    manager.state["currentWeight"] = 200
    assert sensor.is_on is False


def test_availability(manager: PetlibroMqttManager) -> None:
    """A fountain with stale readings is unavailable."""
    assert not manager.available
    with patch("custom_components.petlibro_local.coordinator.time.time", return_value=1000):
        manager.last_seen = 900
        assert manager.available
        manager.last_seen = 820
        assert not manager.available


def test_disconnect_marks_entities_unavailable(manager: PetlibroMqttManager) -> None:
    """Invalidate stale telemetry immediately when the broker disconnects."""
    seen = []
    manager.add_listener(lambda: seen.append(manager.available))
    with patch("custom_components.petlibro_local.coordinator.time.time", return_value=1000):
        manager.last_seen = 999
        assert manager.available
        manager._connection_changed(False)
        assert not manager.available
        manager._connection_changed(True)
        assert not manager.available
    assert seen == [False]

def test_timestamps() -> None:
    """Translate valid timestamps and preserve unknown values."""
    assert filter_replacement({}) is None
    assert last_drink({}) is None
    expected = datetime(2025, 1, 1, tzinfo=UTC)
    assert filter_replacement({"filterNextReplacementTimestamp": 1735689600000}) == expected
    assert last_drink({"lastDrink": 1735689600}) == expected
