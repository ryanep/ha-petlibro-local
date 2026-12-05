"""Passive checks of telemetry on the configured MQTT broker."""

import asyncio
import json
import math

from homeassistant.components import mqtt
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .const import MODEL

TELEMETRY_TIMEOUT = 60


def has_water_reading(payload: str | bytes | bytearray) -> bool:
    """Check for a finite, nonnegative water reading in received telemetry."""
    try:
        message = json.loads(payload)
    except (TypeError, UnicodeDecodeError, ValueError):
        return False
    if not isinstance(message, dict):
        return False
    data = message.get("data", message)
    if not isinstance(data, dict):
        return False
    weight = data.get("currentWeight")
    samples = data.get("content")
    if isinstance(samples, list):
        for sample in reversed(samples):
            if isinstance(sample, dict) and "weight" in sample:
                weight = sample["weight"]
                break
    try:
        return (
            isinstance(weight, int | float)
            and not isinstance(weight, bool)
            and math.isfinite(weight)
            and weight >= 0
        )
    except OverflowError:
        return False


async def async_wait_for_telemetry(hass: HomeAssistant, device_id: str) -> bool:
    """Wait for existing live telemetry from the selected configured device."""
    received = asyncio.Event()

    @callback
    def observe(message: mqtt.ReceiveMessage) -> None:
        if not message.retain and has_water_reading(message.payload):
            received.set()

    try:
        unsubscribe = await mqtt.async_subscribe(
            hass, f"dl/{MODEL}/{device_id}/device/+/post", observe, qos=0
        )
        try:
            async with asyncio.timeout(TELEMETRY_TIMEOUT):
                await received.wait()
        finally:
            unsubscribe()
    except (TimeoutError, HomeAssistantError):
        return False
    return True
