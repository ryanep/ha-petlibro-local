"""Button entities for Petlibro Local."""

from __future__ import annotations

import time

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PetlibroConfigEntry, PetlibroMqttManager
from .entity import PetlibroEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PetlibroConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the refresh button."""
    manager: PetlibroMqttManager = entry.runtime_data
    async_add_entities(
        [
            PetlibroRefreshButton(manager),
            PetlibroResetFilterButton(manager),
            PetlibroMarkCleanedButton(manager),
            PetlibroCalibrationButton(manager, full=False),
            PetlibroCalibrationButton(manager, full=True),
            PetlibroResetCalibrationButton(manager),
        ]
    )


class PetlibroRefreshButton(PetlibroEntity, ButtonEntity):
    """Request current fountain attributes."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC


    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, "refresh")

    async def async_press(self) -> None:
        """Request current state."""
        await self.manager.async_poll()


class PetlibroResetFilterButton(PetlibroEntity, ButtonEntity):
    """Reset the device's filter replacement timer."""

    _attr_entity_category = EntityCategory.CONFIG


    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, "reset_filter")

    async def async_press(self) -> None:
        """Set the next filter replacement date using the configured interval."""
        replacement = int((time.time() + self.manager.filter_lifespan * 86400) * 1000)
        await self.manager.async_set_attributes(
            {"filterNextReplacementTimestamp": replacement}
        )


class PetlibroMarkCleanedButton(PetlibroEntity, ButtonEntity):
    """Record that the fountain was cleaned manually."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, "mark_cleaned")

    @property
    def available(self) -> bool:
        return True

    async def async_press(self) -> None:
        self.manager.mark_cleaned()


class PetlibroCalibrationButton(PetlibroEntity, ButtonEntity):
    """Record an empty or full reservoir reference."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager: PetlibroMqttManager, *, full: bool) -> None:
        super().__init__(manager, "calibrate_full" if full else "calibrate_empty")
        self._full = full

    async def async_press(self) -> None:
        self.manager.calibrate_water(full=self._full)


class PetlibroResetCalibrationButton(PetlibroEntity, ButtonEntity):
    """Clear locally stored reservoir calibration."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager: PetlibroMqttManager) -> None:
        super().__init__(manager, "reset_calibration")

    @property
    def available(self) -> bool:
        return True

    async def async_press(self) -> None:
        self.manager.reset_water_calibration()
