"""Test creation and localization of native Home Assistant entities."""

from unittest.mock import AsyncMock, patch

from pytest_homeassistant.common import MockConfigEntry

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_get_translations


async def test_translated_entities(
    hass: HomeAssistant, entry: MockConfigEntry, entity_registry: er.EntityRegistry
) -> None:
    """Register all entities with translated names and stable unique IDs."""
    with patch(
        "custom_components.petlibro_local.coordinator.PetlibroMqttManager.async_setup",
        new=AsyncMock(),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    registry_entries = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    assert len(registry_entries) == 32
    translations = await async_get_translations(
        hass, "en", "entity", {"petlibro_local"}
    )
    for entity in registry_entries:
        assert entity.translation_key is not None
        assert translations[
            f"component.petlibro_local.entity.{entity.domain}.{entity.translation_key}.name"
        ]
        assert entity.unique_id.startswith("test-fountain_")
