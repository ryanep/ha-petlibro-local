"""Verify local scheduling and coordinator lifecycle with mocked I/O."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.petlibro_local.coordinator import PetlibroMqttManager


@pytest.mark.parametrize(
    ("start", "end", "utc_start", "utc_end", "duration"),
    [
        ("08:00", "20:00", "06:00", "18:00", 720),
        ("23:30", "02:15", "21:30", "00:15", 165),
        ("08:00", "08:00", "06:00", "06:00", 0),
    ],
)
async def test_light_schedule(
    manager: PetlibroMqttManager,
    start: str,
    end: str,
    utc_start: str,
    utc_end: str,
    duration: int,
) -> None:
    """Preserve local times and calculate overnight intervals correctly."""
    manager.hass.config_entries.async_update_entry(
        manager.entry, options={"light_start": start, "light_end": end}
    )
    with (
        patch(
            "custom_components.petlibro_local.coordinator.dt_util.now",
            return_value=datetime(2026, 7, 1, 12, tzinfo=timezone(timedelta(hours=2))),
        ),
        patch.object(manager, "async_set_attributes", new=AsyncMock()) as update,
    ):
        await manager.async_set_light_schedule_enabled(True)
    values = update.await_args.args[0]
    assert values["lightingStartTime"] == start
    assert values["lightingEndTime"] == end
    assert values["lightingStartTimeUtc"] == utc_start
    assert values["lightingEndTimeUtc"] == utc_end
    assert values["lightingTimes"] == duration
    assert manager.state["lightAgingType"] == 2
    assert manager.entry.options == {"light_start": start, "light_end": end}


async def test_resynchronization_refreshes_after_clock_update(
    manager: PetlibroMqttManager,
) -> None:
    """Refresh measurements after the existing clock operation finishes."""
    completed = []

    async def sync_time():
        completed.append("clock")

    async def refresh():
        completed.append("refresh")

    with (
        patch.object(manager, "async_sync_time", side_effect=sync_time),
        patch.object(manager, "async_poll", side_effect=refresh),
    ):
        await manager._async_resynchronize()
    assert completed == ["clock", "refresh"]


async def test_resynchronization_reports_failure(manager: PetlibroMqttManager) -> None:
    """A failed clock operation must not be hidden by a later refresh."""
    with (
        patch.object(
            manager, "async_sync_time", side_effect=HomeAssistantError("Offline")
        ),
        patch.object(manager, "async_poll", new=AsyncMock()) as refresh,
        pytest.raises(HomeAssistantError, match="Offline"),
    ):
        await manager._async_resynchronize()
    refresh.assert_not_awaited()
