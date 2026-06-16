from __future__ import annotations
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback

from .const import DOMAIN, CONF_HOST, CONF_PORT, CONF_SCAN_INTERVAL, DEFAULT_PORT, DEFAULT_SCAN_INTERVAL

class LuxtronikConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is None:
            schema = vol.Schema({
                vol.Required(CONF_HOST): str,
                vol.Optional(CONF_PORT, default=DEFAULT_PORT): int,
                vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): int,
            })
            return self.async_show_form(step_id="user", data_schema=schema)

        await self.async_set_unique_id(f"luxtronik1_{user_input[CONF_HOST]}_{user_input[CONF_PORT]}")
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=f"Luxtronik1 {user_input[CONF_HOST]}", data=user_input)

    @callback
    def async_get_options_flow(self, config_entry):
        return LuxtronikOptionsFlowHandler(config_entry)

class LuxtronikOptionsFlowHandler(config_entries.OptionsFlow):
    def __init__(self, config_entry):
        self.config_entry = config_entry

    async def async_step_init(self, user_input=None):
        if user_input is None:
            schema = vol.Schema({
                vol.Optional(CONF_SCAN_INTERVAL, default=self.config_entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)): int
            })
            return self.async_show_form(step_id="init", data_schema=schema)

        data = dict(self.config_entry.data)
        data[CONF_SCAN_INTERVAL] = user_input[CONF_SCAN_INTERVAL]
        return self.async_create_entry(title="", data=data)
