"""Validate configuration against Home Assistant's MQTT connection."""

import asyncio
from unittest.mock import AsyncMock, Mock, patch

import pytest

from pytest_homeassistant.common import MockConfigEntry

from custom_components.petlibro_local.const import DOMAIN
from custom_components.petlibro_local.coordinator import PetlibroMqttManager
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er


async def test_broker_unavailable(hass: HomeAssistant) -> None:
    """Do not accept a configuration when MQTT is disconnected."""
    form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    with patch("homeassistant.components.mqtt.is_connected", return_value=False):
        result = await hass.config_entries.flow.async_configure(
            form["flow_id"], {"name": "Fountain", "device_id": "test-fountain"}
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    assert not hass.config_entries.async_entries(DOMAIN)
    with (
        patch("homeassistant.components.mqtt.is_connected", return_value=True),
        patch(
            "homeassistant.components.mqtt.async_wait_for_mqtt_client",
            return_value=True,
        ),
        patch(
            "custom_components.petlibro_local.config_flow.async_wait_for_telemetry",
            return_value=True,
        ),
        patch(
            "custom_components.petlibro_local.async_setup_entry",
            new=AsyncMock(return_value=True),
        ),
    ):
        result = await hass.config_entries.flow.async_configure(
            form["flow_id"], {"name": "Fountain", "device_id": "test-fountain"}
        )
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["device_id"] == "test-fountain"


async def test_duplicate(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Reject duplicate entries even if the broker is disconnected."""
    form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {"name": "Fountain", "device_id": "test-fountain"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_no_device_telemetry(hass: HomeAssistant) -> None:
    """A connected broker alone does not establish device availability."""
    form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    with (
        patch(
            "homeassistant.components.mqtt.async_wait_for_mqtt_client",
            return_value=True,
        ),
        patch("homeassistant.components.mqtt.is_connected", return_value=True),
        patch(
            "homeassistant.components.mqtt.async_subscribe",
            new=AsyncMock(side_effect=TimeoutError),
        ),
        patch(
            "custom_components.petlibro_local.async_setup_entry",
            new=AsyncMock(return_value=True),
        ),
    ):
        result = await hass.config_entries.flow.async_configure(
            form["flow_id"], {"name": "Fountain", "device_id": "test-fountain"}
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "no_telemetry"}
    assert not hass.config_entries.async_entries(DOMAIN)


@pytest.mark.parametrize("retained", [True, False])
async def test_passive_telemetry_validation(
    hass: HomeAssistant, retained: bool
) -> None:
    """Accept a live water reading, but not a retained or malformed reading."""
    unsubscribe = Mock()

    async def subscribe(hass, topic, observe, **kwargs):
        observe(Mock(payload="invalid", retain=False))
        observe(Mock(payload='{"currentWeight": 120}', retain=retained))
        return unsubscribe

    form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    with (
        patch(
            "homeassistant.components.mqtt.async_wait_for_mqtt_client",
            return_value=True,
        ),
        patch("homeassistant.components.mqtt.is_connected", return_value=True),
        patch("homeassistant.components.mqtt.async_subscribe", side_effect=subscribe),
        patch("custom_components.petlibro_local.telemetry.TELEMETRY_TIMEOUT", 0.01),
        patch(
            "custom_components.petlibro_local.async_setup_entry",
            new=AsyncMock(return_value=True),
        ),
    ):
        result = await hass.config_entries.flow.async_configure(
            form["flow_id"], {"name": "  ", "device_id": " test-fountain "}
        )
        await hass.async_block_till_done()
    unsubscribe.assert_called_once_with()
    if retained:
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": "no_telemetry"}
    else:
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert result["data"] == {
            "name": "Petlibro Fountain",
            "device_id": "test-fountain",
        }


async def test_broker_disconnect_during_validation(hass: HomeAssistant) -> None:
    """Reject a configuration if the broker disconnects during validation."""
    form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    with (
        patch(
            "homeassistant.components.mqtt.async_wait_for_mqtt_client",
            return_value=True,
        ),
        patch("homeassistant.components.mqtt.is_connected", side_effect=[True, False]),
        patch(
            "custom_components.petlibro_local.config_flow.async_wait_for_telemetry",
            return_value=True,
        ),
    ):
        result = await hass.config_entries.flow.async_configure(
            form["flow_id"], {"name": "Fountain", "device_id": "test-fountain"}
        )
    assert result["errors"] == {"base": "cannot_connect"}


async def test_cancelled_validation_unsubscribes(hass: HomeAssistant) -> None:
    """Do not leave a temporary subscription when the flow is cancelled."""
    from custom_components.petlibro_local.telemetry import async_wait_for_telemetry

    ready = asyncio.Event()
    unsubscribe = Mock()

    async def subscribe(*args, **kwargs):
        ready.set()
        return unsubscribe

    with patch("homeassistant.components.mqtt.async_subscribe", side_effect=subscribe):
        task = asyncio.create_task(async_wait_for_telemetry(hass, "test-fountain"))
        await ready.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    unsubscribe.assert_called_once_with()


async def test_reconfigure_name(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Change the label of the same fountain, keeping its existing entities."""
    with patch.object(PetlibroMqttManager, "async_setup", new=AsyncMock()):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        before = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
        identities = {entity.entity_id: entity.id for entity in before}
        device_id = before[0].device_id
        assert device_id is not None
        form = await entry.start_reconfigure_flow(hass)
        assert form["type"] is FlowResultType.FORM
        assert form["step_id"] == "reconfigure"
        invalid = await hass.config_entries.flow.async_configure(
            form["flow_id"], {"name": " "}
        )
        assert invalid["errors"] == {"name": "invalid_name"}
        assert entry.data["name"] == "Fountain"
        result = await hass.config_entries.flow.async_configure(
            form["flow_id"], {"name": " Kitchen fountain "}
        )
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.title == "Kitchen fountain"
    assert entry.data == {"name": "Kitchen fountain", "device_id": "test-fountain"}
    assert entry.unique_id == "test-fountain"
    assert entry.runtime_data.name == "Kitchen fountain"
    after = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    assert {entity.entity_id: entity.id for entity in after} == identities
    assert {entity.device_id for entity in after} == {device_id}
    device = device_registry.async_get(device_id)
    assert device is not None
    assert device.name == "Kitchen fountain"
