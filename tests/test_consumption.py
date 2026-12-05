"""Test local consumption persistence and calendar-day rollover."""

from datetime import datetime
from unittest.mock import patch

from custom_components.petlibro_local.coordinator import PetlibroMqttManager


def test_yesterday_rollover(manager: PetlibroMqttManager) -> None:
    manager._consumption_date = "2026-12-04"
    manager._daily_consumption = 120.5
    with patch("custom_components.petlibro_local.coordinator.dt_util.now", return_value=datetime(2026, 12, 5)):
        assert manager._rollover_consumption()
        manager._update_consumption_state()
        assert manager.state["dailyConsumption"] == 0
        assert manager.state["yesterdayConsumption"] == 120.5
        assert not manager._rollover_consumption()
    with patch("custom_components.petlibro_local.coordinator.dt_util.now", return_value=datetime(2026, 12, 8)):
        assert manager._rollover_consumption()
        manager._update_consumption_state()
        assert manager.state["yesterdayConsumption"] is None
