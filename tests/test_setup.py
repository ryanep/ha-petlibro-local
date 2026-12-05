"""Verify startup connection checks before entities are registered."""

from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.petlibro_local.coordinator import PetlibroMqttManager
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady


@pytest.mark.parametrize("client_ready", [False, True])
async def test_unavailable_broker(
    hass: HomeAssistant, entry: MockConfigEntry, client_ready: bool
) -> None:
    """Retry startup instead of subscribing on a disconnected broker."""
    manager = PetlibroMqttManager(hass, entry)
    with (
        patch(
            "homeassistant.components.mqtt.async_wait_for_mqtt_client",
            return_value=client_ready,
        ),
        patch("homeassistant.components.mqtt.is_connected", return_value=False),
        patch(
            "homeassistant.components.mqtt.async_subscribe", new=AsyncMock()
        ) as subscribe,
        patch(
            "homeassistant.components.mqtt.async_subscribe_connection_status",
            side_effect=ConfigEntryNotReady("MQTT disconnected"),
        ) as status,
    ):
        with pytest.raises(ConfigEntryNotReady, match="MQTT"):
            await manager.async_setup()
    subscribe.assert_not_awaited()
    status.assert_not_called()
