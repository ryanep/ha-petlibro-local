"""Test local consumption persistence and calendar-day rollover."""

from datetime import datetime
from unittest.mock import patch

import pytest

from custom_components.petlibro_local.coordinator import PetlibroMqttManager


def test_yesterday_rollover(manager: PetlibroMqttManager) -> None:
    manager._consumption_date = "2026-12-04"
    manager._daily_consumption = 120.5
    with patch(
        "custom_components.petlibro_local.coordinator.dt_util.now",
        return_value=datetime(2026, 12, 5),
    ):
        assert manager._rollover_consumption()
        manager._update_consumption_state()
        assert manager.state["dailyConsumption"] == 0
        assert manager.state["yesterdayConsumption"] == 120.5
        assert not manager._rollover_consumption()
    with patch(
        "custom_components.petlibro_local.coordinator.dt_util.now",
        return_value=datetime(2026, 12, 8),
    ):
        assert manager._rollover_consumption()
        manager._update_consumption_state()
        assert manager.state["yesterdayConsumption"] is None


def test_drinking_history(manager: PetlibroMqttManager) -> None:
    """Keep a bounded list of accepted estimates across storage reloads."""
    with patch(
        "custom_components.petlibro_local.coordinator.time.time", return_value=1000
    ):
        manager._weight_seen_at = 999
        manager._record_drink(500, 480)
        manager._record_drink(480, 460)
    assert manager.drinking_history == [{"timestamp": 1000, "grams": 20.0}]
    stored = manager._consumption_snapshot()
    restored = PetlibroMqttManager(manager.hass, manager.entry)
    restored._restore_consumption(stored)
    assert restored.drinking_history == manager.drinking_history
    assert restored.state.get("lastDrink") == 1000


async def test_history_storage(manager: PetlibroMqttManager) -> None:
    """Persist only the latest 100 events and preserve older storage formats."""
    manager._restore_consumption(
        {
            "daily_consumption": 45,
            "last_drink": 12345,
        }
    )
    assert manager.drinking_history == []
    assert manager.state["dailyConsumption"] == 45
    assert manager.state["yesterdayConsumption"] is None
    manager._restore_consumption(
        {
            "drinking_history": [
                {"timestamp": float(i), "grams": 10.0} for i in range(120)
            ],
        }
    )
    await manager._store.async_save(manager._consumption_snapshot())
    restored = PetlibroMqttManager(manager.hass, manager.entry)
    stored = await restored._store.async_load()
    assert stored is not None
    restored._restore_consumption(stored)
    assert len(restored.drinking_history) == 100
    assert restored.drinking_history[0]["timestamp"] == 20.0
    from custom_components.petlibro_local.sensor import PetlibroDrinkingHistorySensor

    sensor = PetlibroDrinkingHistorySensor(restored)
    assert sensor.available
    assert sensor.native_value == 100
    assert sensor.extra_state_attributes["events"] == restored.drinking_history


def test_water_volume() -> None:
    from custom_components.petlibro_local.sensor import water_volume

    assert water_volume({"currentWeight": 1250}) == 1250
    assert water_volume({}) is None
    assert water_volume({"currentWeight": -1}) is None
    assert water_volume({"currentWeight": float("nan")}) is None
    assert water_volume({"currentWeight": True}) is None


@pytest.mark.parametrize(
    ("previous", "current", "last_seen"),
    [
        (None, 480, 999),
        (500, None, 999),
        (500, 480, 0),
        (500, 480, 879),
        (500, 499, 999),
        (500, 510, 999),
        (1000, 400, 999),
        (500, float("nan"), 999),
        (20, True, 999),
        (20, -1, 999),
        (True, 0, 999),
        (-1, 0, 999),
    ],
)
def test_ignore_unreliable_drink_estimates(
    manager: PetlibroMqttManager, previous, current, last_seen: float
) -> None:
    """Do not count missing, stale, or implausible weight changes."""
    manager._weight_seen_at = last_seen
    with patch("time.time", return_value=1000):
        manager._record_drink(previous, current)
    assert manager.drinking_history == []
    assert manager._daily_consumption == 0


def test_restore_malformed_history(manager: PetlibroMqttManager) -> None:
    """Ignore malformed history entries while retaining valid local totals."""
    manager._restore_consumption(
        {"daily_consumption": 20, "drinking_history": "invalid"}
    )
    assert manager.drinking_history == []
    assert manager.state["dailyConsumption"] == 20
    manager._restore_consumption(
        {
            "daily_consumption": 20,
            "drinking_history": [
                None,
                {"timestamp": "invalid", "grams": 10},
                {"timestamp": 123, "grams": float("nan")},
                {"timestamp": 456, "grams": 20},
            ],
        }
    )
    assert manager.drinking_history == [{"timestamp": 456.0, "grams": 20.0}]


def test_midnight_tick_preserves_previous_day(manager: PetlibroMqttManager) -> None:
    """Reset the daily total and notify listeners at the day boundary."""
    manager._consumption_date = "2026-12-04"
    manager._daily_consumption = 35
    received = []
    remove_listener = manager.add_listener(
        lambda: received.append(manager.state["yesterdayConsumption"])
    )
    with patch(
        "custom_components.petlibro_local.coordinator.dt_util.now",
        return_value=datetime(2026, 12, 5),
    ):
        manager._availability_tick(None)
        assert manager.state["dailyConsumption"] == 0
        assert manager.state["yesterdayConsumption"] == 35
        remove_listener()
        manager._availability_tick(None)
    assert received == [35]
