"""Test creation and localization of native Home Assistant entities."""

from unittest.mock import AsyncMock, patch
import time

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.petlibro_local.coordinator import PetlibroMqttManager
from homeassistant.core import HomeAssistant
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.icon import async_get_icons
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
    registry_entries = er.async_entries_for_config_entry(
        entity_registry, entry.entry_id
    )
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
        assert entity.original_icon is None

    icons = await async_get_icons(hass, "entity", {"petlibro_local"})
    entity_icons = icons["petlibro_local"]
    assert entity_icons["switch"]["pump"]["default"] == "mdi:water-pump"
    assert entity_icons["binary_sensor"]["low_water"]["default"] == "mdi:water-alert"
    assert entity_icons["sensor"]["water_percentage"]["default"] == "mdi:water-percent"
    for platform, definitions in entity_icons.items():
        for key in definitions:
            assert (
                f"component.petlibro_local.entity.{platform}.{key}.name" in translations
            )


async def test_entity_availability(
    hass: HomeAssistant, entry: MockConfigEntry, entity_registry: er.EntityRegistry
) -> None:
    """Live entities follow availability while local reminders remain usable."""
    with patch.object(PetlibroMqttManager, "async_setup", new=AsyncMock()):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    manager = entry.runtime_data
    manager.last_seen = time.time()
    manager.state["currentWeight"] = 120
    manager._notify()
    assert hass.states.get("sensor.fountain_water_weight").state == "120"
    volume = hass.states.get("sensor.fountain_estimated_water_volume")
    assert volume is not None
    assert volume.attributes["device_class"] == "volume_storage"
    assert volume.attributes["state_class"] == "measurement"
    manager._connection_changed(False)
    assert hass.states.get("sensor.fountain_water_weight").state == "unavailable"
    assert hass.states.get("number.fountain_cleaning_interval").state == "7"
    assert hass.states.get("binary_sensor.fountain_cleaning_due").state == "unknown"
    manager.last_seen = time.time()
    manager.state["currentWeight"] = 150
    manager._notify()
    assert hass.states.get("sensor.fountain_water_weight").state == "150"
    assert hass.states.get("number.fountain_cleaning_interval").state == "7"


@pytest.mark.parametrize(
    ("domain", "service", "entity_id", "data", "method"),
    [
        ("button", "press", "button.fountain_refresh_state", {}, "async_poll"),
        ("switch", "turn_on", "switch.fountain_pump", {}, "async_set_attributes"),
        (
            "number",
            "set_value",
            "number.fountain_flow_on_duration",
            {"value": 10},
            "async_set_attributes",
        ),
        (
            "select",
            "select_option",
            "select.fountain_flow_mode",
            {"option": "Continuous"},
            "async_set_attributes",
        ),
        (
            "time",
            "set_value",
            "time.fountain_light_start",
            {"time": "10:30:00"},
            "_async_publish_light_schedule",
        ),
        (
            "switch",
            "turn_on",
            "switch.fountain_light_schedule",
            {},
            "_async_publish_light_schedule",
        ),
    ],
)
async def test_action_error_is_reported(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    domain: str,
    service: str,
    entity_id: str,
    data: dict,
    method: str,
) -> None:
    """Keep adapter failures visible to the caller of a Home Assistant action."""
    with patch.object(PetlibroMqttManager, "async_setup", new=AsyncMock()):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    manager = entry.runtime_data
    manager.last_seen = time.time()
    manager._notify()
    previous_options = dict(entry.options)
    previous_state = hass.states.get(entity_id).state
    with patch.object(
        manager, method, side_effect=HomeAssistantError("Simulated connection failure")
    ):
        with pytest.raises(HomeAssistantError, match="Simulated connection failure"):
            await hass.services.async_call(
                domain,
                service,
                {"entity_id": entity_id, **data},
                blocking=True,
            )
    assert entry.options == previous_options
    if domain != "button":
        assert hass.states.get(entity_id).state == previous_state


async def test_device_metadata(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Expose known hardware information and update versions when reported."""
    with patch.object(PetlibroMqttManager, "async_setup", new=AsyncMock()):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    manager = entry.runtime_data
    device = device_registry.async_get_device_by_identifier(
        ("petlibro_local", "test-fountain"), entry.entry_id
    )
    assert device is not None
    assert device.manufacturer == "Petlibro"
    assert device.model == "Dockstream 2 Smart Fountain"
    assert device.model_id == "PLWF106"
    assert device.sw_version is None
    manager.state.update(softwareVersion="0.0.17", hardwareVersion="1.0")
    manager._notify()
    updated = device_registry.async_get(device.id)
    assert updated is not None
    assert updated.sw_version == "0.0.17"
    assert updated.hw_version == "1.0"
    manager.state.update(softwareVersion=None, hardwareVersion="")
    manager._notify()
    updated = device_registry.async_get(device.id)
    assert updated is not None
    assert updated.sw_version == "0.0.17"
    assert updated.hw_version == "1.0"

    categories = {
        entity.translation_key: entity.entity_category
        for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    }
    for key in (
        "flow_on_duration",
        "flow_off_interval",
        "low_water_threshold",
        "flow_mode",
        "light_schedule",
        "light_start",
        "light_end",
        "filter_indicator",
        "reset_filter",
        "mark_cleaned",
    ):
        assert categories[key] is EntityCategory.CONFIG
    for key in ("refresh", "wifi_signal", "cleaning_due", "last_cleaned"):
        assert categories[key] is EntityCategory.DIAGNOSTIC
    assert categories["pump"] is None
    assert categories["low_water"] is None


async def test_device_versions_at_setup(
    hass: HomeAssistant, entry: MockConfigEntry, device_registry: dr.DeviceRegistry
) -> None:
    """Register versions already known when the platforms start."""

    async def setup(manager: PetlibroMqttManager) -> None:
        manager.state.update(softwareVersion="0.0.17", hardwareVersion="1.0")
        manager._notify()

    with patch.object(PetlibroMqttManager, "async_setup", new=setup):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    device = device_registry.async_get_device_by_identifier(
        ("petlibro_local", "test-fountain"), entry.entry_id
    )
    assert device is not None
    assert device.sw_version == "0.0.17"
    assert device.hw_version == "1.0"


async def test_refresh_button(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """A refresh action uses the existing adapter and records a button press."""
    with patch.object(PetlibroMqttManager, "async_setup", new=AsyncMock()):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    manager = entry.runtime_data
    manager.last_seen = time.time()
    manager._notify()
    with patch.object(manager, "async_poll", new=AsyncMock()) as refresh:
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.fountain_refresh_state"},
            blocking=True,
        )
    refresh.assert_awaited_once_with()


@pytest.mark.parametrize(
    ("platform", "key", "service", "data", "state"),
    [
        ("switch", "pump", "turn_on", {}, "on"),
        ("switch", "pump", "turn_off", {}, "off"),
        ("switch", "light", "turn_on", {}, "on"),
        ("switch", "light", "turn_off", {}, "off"),
        ("switch", "filter_indicator", "turn_on", {}, "on"),
        ("switch", "filter_indicator", "turn_off", {}, "off"),
        ("switch", "light_schedule", "turn_on", {}, "on"),
        ("switch", "light_schedule", "turn_off", {}, "off"),
        ("number", "flow_on_duration", "set_value", {"value": 10}, "10.0"),
        (
            "select",
            "flow_mode",
            "select_option",
            {"option": "Continuous"},
            "Continuous",
        ),
        ("time", "light_start", "set_value", {"time": "10:30:00"}, "10:30:00"),
        ("time", "light_end", "set_value", {"time": "18:45:00"}, "18:45:00"),
    ],
)
async def test_entity_services(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
    platform: str,
    key: str,
    service: str,
    data: dict,
    state: str,
) -> None:
    """Exercise the Home Assistant entity APIs with a simulated device adapter."""
    with patch.object(PetlibroMqttManager, "async_setup", new=AsyncMock()):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    manager = entry.runtime_data
    manager.last_seen = time.time()
    manager._notify()

    async def apply_attributes(values):
        manager.state.update(values)
        manager._notify()

    entity_id = entity_registry.async_get_entity_id(
        platform, "petlibro_local", f"test-fountain_{key}"
    )
    assert entity_id is not None
    with (
        patch.object(manager, "async_set_attributes", side_effect=apply_attributes),
        patch.object(manager, "_async_publish_light_schedule", new=AsyncMock()),
    ):
        await hass.services.async_call(
            platform, service, {"entity_id": entity_id, **data}, blocking=True
        )
        await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == state
    if platform == "time":
        assert entry.options[key] == state[:5]
