"""Verify startup connection checks before entities are registered."""

from datetime import timedelta
import time
from unittest.mock import AsyncMock, Mock, patch

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.petlibro_local.coordinator import PetlibroMqttManager
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util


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
        with pytest.raises(ConfigEntryNotReady) as caught:
            await manager.async_setup()
    assert caught.value.translation_domain == "petlibro_local"
    assert caught.value.translation_key == "mqtt_unavailable"
    translations = await async_get_translations(
        hass, "en", "exceptions", {"petlibro_local"}
    )
    assert translations[
        "component.petlibro_local.exceptions.mqtt_unavailable.message"
    ] == ("Home Assistant MQTT is not available")
    subscribe.assert_not_awaited()
    status.assert_not_called()


@pytest.mark.parametrize("setup_succeeds", [True, False])
async def test_entry_unloads_subscriptions(
    hass: HomeAssistant, entry: MockConfigEntry, setup_succeeds: bool
) -> None:
    """Exercise the normal entry lifecycle with mocked MQTT transport."""
    unsubscribe = Mock()
    disconnect_status = Mock()
    disconnect_ready = Mock()
    cancel_timer = Mock()
    initial_manager = PetlibroMqttManager(hass, entry)
    yesterday = (dt_util.now().date() - timedelta(days=1)).isoformat()
    await initial_manager._store.async_save(
        {"consumption_date": yesterday, "daily_consumption": 25, "last_drink": 0}
    )

    def on_subscribe_done(hass, topic, qos, ready):
        ready()
        return disconnect_ready

    with (
        patch(
            "homeassistant.components.mqtt.async_wait_for_mqtt_client",
            return_value=True,
        ),
        patch("homeassistant.components.mqtt.is_connected", return_value=True),
        patch(
            "homeassistant.components.mqtt.async_subscribe_connection_status",
            return_value=disconnect_status,
        ),
        patch(
            "homeassistant.components.mqtt.async_on_subscribe_done",
            side_effect=on_subscribe_done,
        ),
        patch(
            "homeassistant.components.mqtt.async_subscribe", return_value=unsubscribe
        ),
        patch(
            "custom_components.petlibro_local.coordinator.async_track_time_interval",
            return_value=cancel_timer,
        ),
        patch.object(
            PetlibroMqttManager,
            "_async_resynchronize",
            new=AsyncMock(
                side_effect=None
                if setup_succeeds
                else HomeAssistantError("MQTT disconnected")
            ),
        ) as resynchronize,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id) is setup_succeeds
        await hass.async_block_till_done()
        manager = entry.runtime_data
        if setup_succeeds:
            assert entry.state is ConfigEntryState.LOADED
            assert manager._listeners
            assert manager.state["dailyConsumption"] == 0
            assert manager.state["yesterdayConsumption"] == 25
            manager._connection_changed(False)
            assert not manager.available
            manager._subscription_ready()
            await hass.async_block_till_done()
            assert resynchronize.await_count == 2
            manager.set_local_option("cleaning_interval", 10)
            manager._weight_seen_at = time.time()
            manager._record_drink(100, 80)
            assert manager.state["dailyConsumption"] == 20
            assert await hass.config_entries.async_reload(entry.entry_id)
            await hass.async_block_till_done()
            assert not manager._listeners
            manager = entry.runtime_data
            assert entry.state is ConfigEntryState.LOADED
            assert manager.cleaning_interval == 10
            assert manager.state["dailyConsumption"] == 20
            assert manager.state["yesterdayConsumption"] == 25
            assert not manager.available
        else:
            assert entry.state is ConfigEntryState.SETUP_RETRY
            assert not hass.states.get("sensor.fountain_water_weight")
            assert entry.error_reason_translation_domain == "petlibro_local"
            assert entry.error_reason_translation_key == "subscription_not_ready"
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert not manager._listeners
    expected_unloads = 2 if setup_succeeds else 1
    assert unsubscribe.call_count == expected_unloads
    assert disconnect_status.call_count == expected_unloads
    assert disconnect_ready.call_count == expected_unloads
    assert cancel_timer.call_count == expected_unloads
