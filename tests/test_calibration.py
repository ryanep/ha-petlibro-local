"""Test local reservoir calibration using synthetic readings."""

import time
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.petlibro_local.coordinator import PetlibroMqttManager
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError


def reading(manager: PetlibroMqttManager, weight: float) -> None:
    """Supply a recent simulated weight reading."""
    manager.last_seen = manager._weight_seen_at = time.time()
    manager.state.update(currentWeight=weight, weightPercent=45, lowWater=200)
    manager._notify()


async def test_calibrate_reservoir(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Calibrate through HA buttons and retain the references on reload."""
    with patch.object(PetlibroMqttManager, "async_setup", new=AsyncMock()):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        manager = entry.runtime_data
        reading(manager, 500)
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.fountain_calibrate_empty"},
            blocking=True,
        )
        reading(manager, 3500)
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.fountain_calibrate_full"},
            blocking=True,
        )
        reading(manager, 500)
        assert (
            float(hass.states.get("sensor.fountain_estimated_water_volume").state) == 0
        )
        assert hass.states.get("binary_sensor.fountain_low_water").state == "on"
        manager.state["lowWater"] = 0
        manager._notify()
        assert hass.states.get("binary_sensor.fountain_low_water").state == "on"
        reading(manager, 400)
        assert float(hass.states.get("sensor.fountain_water_percentage").state) == 0
        reading(manager, 3600)
        assert float(hass.states.get("sensor.fountain_water_percentage").state) == 100
        reading(manager, 2000)
        assert (
            float(hass.states.get("sensor.fountain_estimated_water_volume").state)
            == 1500
        )
        assert float(hass.states.get("sensor.fountain_water_percentage").state) == 50
        assert float(hass.states.get("sensor.fountain_water_weight").state) == 2000
        assert hass.states.get("binary_sensor.fountain_low_water").state == "off"
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        manager = entry.runtime_data
        reading(manager, 3500)
        assert float(hass.states.get("sensor.fountain_water_percentage").state) == 100
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.fountain_reset_calibration"},
            blocking=True,
        )
        assert float(hass.states.get("sensor.fountain_water_percentage").state) == 45
        assert (
            float(hass.states.get("sensor.fountain_estimated_water_volume").state)
            == 3500
        )


async def test_invalid_calibration(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Require a fresh weight and a full reference greater than empty."""
    with patch.object(PetlibroMqttManager, "async_setup", new=AsyncMock()):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    manager = entry.runtime_data
    reading(manager, 500)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.fountain_calibrate_full"},
            blocking=True,
        )
    manager._weight_seen_at = 0
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.fountain_calibrate_empty"},
            blocking=True,
        )
    reading(manager, 500)
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.fountain_calibrate_empty"},
        blocking=True,
    )
    before = dict(entry.options)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.fountain_calibrate_full"},
            blocking=True,
        )
    assert entry.options == before
    reading(manager, 400)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.fountain_calibrate_full"},
            blocking=True,
        )
    assert entry.options == before


@pytest.mark.parametrize("weight", [float("nan"), -1, True, None, 10**400])
async def test_reject_invalid_reference(manager: PetlibroMqttManager, weight) -> None:
    """Invalid measurements cannot overwrite saved calibration."""
    manager.last_seen = manager._weight_seen_at = time.time()
    manager.state["currentWeight"] = weight
    with pytest.raises(ServiceValidationError):
        manager.calibrate_water(full=False)
    assert not manager.entry.options


def test_recalibration_preserves_other_options(manager: PetlibroMqttManager) -> None:
    """Starting another empty/full calibration clears only the previous full point."""
    manager.set_local_option("cleaning_interval", 10)
    reading(manager, 500)
    manager.calibrate_water(full=False)
    reading(manager, 3500)
    manager.calibrate_water(full=True)
    reading(manager, 600)
    manager.calibrate_water(full=False)
    assert manager.calibration_range is None
    assert manager.water_volume == 600
    assert manager.water_percentage == 45
    assert manager.cleaning_interval == 10
    manager.reset_water_calibration()
    assert manager.entry.options == {"cleaning_interval": 10}


def test_stale_reference(manager: PetlibroMqttManager) -> None:
    """Other live telemetry must not make an old weight eligible for calibration."""
    reading(manager, 500)
    manager._weight_seen_at -= 121
    with pytest.raises(ServiceValidationError):
        manager.calibrate_water(full=False)


def test_reset_restores_uncalibrated_threshold(manager: PetlibroMqttManager) -> None:
    """Preserve the original threshold comparison without calibration."""
    from custom_components.petlibro_local.binary_sensor import PetlibroLowWaterSensor

    sensor = PetlibroLowWaterSensor(manager)
    reading(manager, 0)
    manager.state["lowWater"] = 0
    assert sensor.is_on is False
    manager.calibrate_water(full=False)
    reading(manager, 3000)
    manager.calibrate_water(full=True)
    reading(manager, 0)
    manager.state["lowWater"] = 0
    assert sensor.is_on is True
    manager.reset_water_calibration()
    assert sensor.is_on is False


def test_calibration_preserves_consumption(manager: PetlibroMqttManager) -> None:
    """Calibration and reset must not rewrite historical drinking estimates."""
    now = time.time()
    manager._restore_consumption(
        {
            "daily_consumption": 40,
            "yesterday_consumption": 80,
            "last_drink": now,
            "drinking_history": [{"timestamp": now, "grams": 40}],
        }
    )
    reading(manager, 500)
    manager.calibrate_water(full=False)
    reading(manager, 3500)
    manager.calibrate_water(full=True)
    manager.reset_water_calibration()
    assert manager.state["dailyConsumption"] == 40
    assert manager.state["yesterdayConsumption"] == 80
    assert manager.state["lastDrink"] == now
    assert manager.drinking_history == [{"timestamp": now, "grams": 40}]
