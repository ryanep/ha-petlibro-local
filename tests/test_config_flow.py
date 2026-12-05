"""Validate configuration against Home Assistant's MQTT connection."""

from unittest.mock import AsyncMock, patch

from pytest_homeassistant.common import MockConfigEntry

from custom_components.petlibro_local.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType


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
        patch("homeassistant.components.mqtt.async_wait_for_mqtt_client", return_value=True),
        patch("custom_components.petlibro_local.async_setup_entry", new=AsyncMock(return_value=True)),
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
