"""Test local maintenance settings and reminders."""

from unittest.mock import AsyncMock, patch

from custom_components.petlibro_local.button import PetlibroResetFilterButton
from custom_components.petlibro_local.coordinator import PetlibroMqttManager
from custom_components.petlibro_local.number import PetlibroFilterLifespan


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
