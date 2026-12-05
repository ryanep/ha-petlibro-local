"""Verify passive state updates without contacting a device."""

import json
from unittest.mock import Mock, patch

import pytest

from custom_components.petlibro_local.coordinator import PetlibroMqttManager


@pytest.mark.parametrize("payload", ["invalid", "[]", "null", b"\xff"])
def test_invalid_telemetry_is_ignored(
    manager: PetlibroMqttManager, payload: str | bytes
) -> None:
    """Invalid input must not produce a measurement or mark a device available."""
    manager._message_received(Mock(payload=payload))
    assert not manager.available
    assert manager.state == {}


@pytest.mark.parametrize(
    ("data", "weight", "percent"),
    [
        ({"currentWeight": 100, "weightPercent": 50}, 100, 50),
        ({"content": [{"weight": 110}, {"weight": 120, "weightPercent": 60}]}, 120, 60),
    ],
)
def test_received_water_state(
    manager: PetlibroMqttManager,
    data: dict,
    weight: int,
    percent: int,
) -> None:
    """Update entities from a normal synthetic reading and omit private fields."""
    listener = Mock()
    manager.add_listener(listener)
    with patch("time.time", return_value=1000):
        manager.last_seen = 999
        manager._message_received(
            Mock(
                payload=json.dumps(
                    {"data": {**data, "wifiPassword": "synthetic-secret"}}
                ),
                topic="test",
            )
        )
        assert manager.available
    assert manager.state["currentWeight"] == weight
    assert manager.state["weightPercent"] == percent
    assert "wifiPassword" not in manager.state
    assert "content" not in manager.state
    listener.assert_called_once_with()


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({"data": None, "currentWeight": 120}, 120),
        ({"content": []}, 100),
        ({"content": [{"weight": 130}, {"other": 1}, None]}, 130),
        ({"content": [None, {"other": 1}]}, 100),
    ],
)
def test_partial_measurements(
    manager: PetlibroMqttManager, data: dict, expected: int
) -> None:
    """Retain prior measurements when samples omit weight or percentage."""
    manager.state.update(currentWeight=100, weightPercent=40)
    with patch("time.time", return_value=1000):
        manager.last_seen = 999
        manager._message_received(Mock(payload=json.dumps(data), topic="test"))
    assert manager.state["currentWeight"] == expected
    assert manager.state["weightPercent"] == 40
    assert "content" not in manager.state
