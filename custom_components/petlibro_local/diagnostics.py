"""Privacy-safe integration diagnostics."""

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import PetlibroConfigEntry, PetlibroMqttManager


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: PetlibroConfigEntry
) -> dict[str, Any]:
    """Expose status without device IDs, raw telemetry or private history."""
    manager = getattr(entry, "runtime_data", None)
    telemetry = None
    if isinstance(manager, PetlibroMqttManager):
        telemetry = {
            "available": manager.available,
            "water_level_received": "currentWeight" in manager.state,
        }
    return {"entry_state": entry.state.value, "telemetry": telemetry}
