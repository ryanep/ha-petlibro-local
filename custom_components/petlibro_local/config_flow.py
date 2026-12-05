"""Config flow for Petlibro Local."""

from __future__ import annotations

import probatio

from homeassistant import config_entries
from homeassistant.components import mqtt
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_NAME

from .const import CONF_DEVICE_ID, DOMAIN
from .telemetry import async_wait_for_telemetry


class PetlibroLocalConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure a PLWF106 by its MQTT topic identifier."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, str] | None = None
    ) -> ConfigFlowResult:
        """Handle manual configuration."""
        errors: dict[str, str] = {}
        if user_input is not None:
            device_id = user_input[CONF_DEVICE_ID].strip()
            invalid_character = any(ord(character) < 32 for character in device_id)
            if (
                not device_id
                or invalid_character
                or "/" in device_id
                or "+" in device_id
                or "#" in device_id
            ):
                errors[CONF_DEVICE_ID] = "invalid_device_id"
            else:
                await self.async_set_unique_id(device_id)
                self._abort_if_unique_id_configured()
                if not await mqtt.async_wait_for_mqtt_client(
                    self.hass
                ) or not mqtt.is_connected(self.hass):
                    errors["base"] = "cannot_connect"
                elif not await async_wait_for_telemetry(self.hass, device_id):
                    errors["base"] = "no_telemetry"
                elif not mqtt.is_connected(self.hass):
                    errors["base"] = "cannot_connect"
                else:
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(
                        title=user_input[CONF_NAME].strip() or "Petlibro Fountain",
                        data={
                            CONF_NAME: user_input[CONF_NAME].strip()
                            or "Petlibro Fountain",
                            CONF_DEVICE_ID: device_id,
                        },
                    )

        schema = probatio.Schema(
            {
                probatio.Required(CONF_NAME, default="Petlibro Fountain"): str,
                probatio.Required(CONF_DEVICE_ID): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, str] | None = None
    ) -> ConfigFlowResult:
        """Reconfigure the label without changing the device identity."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input[CONF_NAME].strip()
            if name:
                return self.async_update_reload_and_abort(
                    entry,
                    title=name,
                    data_updates={CONF_NAME: name},
                    reload_even_if_entry_is_unchanged=False,
                )
            errors[CONF_NAME] = "invalid_name"

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                probatio.Schema({probatio.Required(CONF_NAME): str}),
                {CONF_NAME: entry.data[CONF_NAME]},
            ),
            errors=errors,
        )
