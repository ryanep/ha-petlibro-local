"""Test local maintenance settings and reminders."""

from unittest.mock import AsyncMock, patch

from custom_components.petlibro_local.button import PetlibroResetFilterButton
from custom_components.petlibro_local.coordinator import PetlibroMqttManager
from custom_components.petlibro_local.number import PetlibroFilterLifespan
from custom_components.petlibro_local.binary_sensor import PetlibroFilterDueSensor
from custom_components.petlibro_local.sensor import filter_days_remaining


async def test_filter_lifespan(manager: PetlibroMqttManager) -> None:
    """Retain the existing default and persist a changed interval."""
    number = PetlibroFilterLifespan(manager)
    assert number.native_value == 30
    await number.async_set_native_value(45)
    assert number.native_value == 45
    assert manager.entry.options["filter_lifespan"] == 45
    with (
        patch.object(manager, "async_set_attributes", new=AsyncMock()) as update,
        patch("custom_components.petlibro_local.button.time.time", return_value=1000),
    ):
        await PetlibroResetFilterButton(manager).async_press()
    update.assert_awaited_once_with(
        {"filterNextReplacementTimestamp": (1000 + 45 * 86400) * 1000}
    )


async def test_cleaning_reminder(manager: PetlibroMqttManager) -> None:
    """Track cleaning locally without making a device request."""
    from custom_components.petlibro_local.binary_sensor import PetlibroCleaningDueSensor
    from custom_components.petlibro_local.button import PetlibroMarkCleanedButton
    from custom_components.petlibro_local.number import PetlibroCleaningInterval

    due = PetlibroCleaningDueSensor(manager)
    interval = PetlibroCleaningInterval(manager)
    assert due.is_on is None
    assert due.available
    assert interval.native_value == 7
    await interval.async_set_native_value(3)
    with patch(
        "custom_components.petlibro_local.coordinator.time.time", return_value=1000
    ):
        await PetlibroMarkCleanedButton(manager).async_press()
        assert due.is_on is False
        from custom_components.petlibro_local.sensor import PetlibroLastCleanedSensor

        assert PetlibroLastCleanedSensor(manager).native_value.timestamp() == 1000
    with patch(
        "custom_components.petlibro_local.coordinator.time.time",
        return_value=1000 + 3 * 86400,
    ):
        assert due.is_on is True
        await PetlibroMarkCleanedButton(manager).async_press()
        assert due.is_on is False


def test_filter_countdown(manager: PetlibroMqttManager) -> None:
    """Show unknown until a replacement date is reported and never negative days."""
    sensor = PetlibroFilterDueSensor(manager)
    with patch("time.time", return_value=1000):
        assert sensor.is_on is None
        assert filter_days_remaining(manager.state) is None
        manager.state["filterNextReplacementTimestamp"] = (1000 + 4 * 86400) * 1000
        assert sensor.is_on is False
        assert filter_days_remaining(manager.state) == 4
        manager.state["filterNextReplacementTimestamp"] = (1000 + 3 * 86400) * 1000
        assert sensor.is_on is True
        manager.state["filterNextReplacementTimestamp"] = 999000
        assert sensor.is_on is True
        assert filter_days_remaining(manager.state) == 0
