from __future__ import annotations

import asyncio
import logging

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, CONF_HOST
from .coordinator import LuxtronikCoordinator
from .protocol import LuxtronikClient

_LOGGER = logging.getLogger(__name__)

WW_OPTIONS = ["Auto", "Party", "Ferien", "Aus"]
WW_MODE_TO_CODE = {"Auto": 0, "Party": 2, "Ferien": 3, "Aus": 4}
CODE_TO_WW_MODE = {v: k for k, v in WW_MODE_TO_CODE.items()}

HEATING_OPTIONS = ["Auto", "Aus"]
HEATING_MODE_TO_CODE = {"Auto": 0, "Aus": 4}
CODE_TO_HEATING_MODE = {v: k for k, v in HEATING_MODE_TO_CODE.items()}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator: LuxtronikCoordinator = data["coordinator"]
    client: LuxtronikClient = data["client"]
    host = entry.data.get(CONF_HOST, "unknown")

    async_add_entities(
        [
            LuxtronikWarmwaterModeSelect(coordinator, client, entry.entry_id, host),
            LuxtronikHeatingModeSelect(coordinator, client, entry.entry_id, host),
        ]
    )


class _LuxDeviceMixin:
    def __init__(self, entry_id: str, host: str) -> None:
        self._entry_id = entry_id
        self._host = host

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry_id)},
            name="Wärmepumpe",
            manufacturer="Luxtronik",
            model="Luxtronik 1",
        )


class LuxtronikWarmwaterModeSelect(_LuxDeviceMixin, CoordinatorEntity[LuxtronikCoordinator], SelectEntity):
    _attr_name = "Wärmepumpe Modus Warmwasser"
    _attr_icon = "mdi:water-boiler"
    _attr_options = WW_OPTIONS

    def __init__(self, coordinator: LuxtronikCoordinator, client: LuxtronikClient, entry_id: str, host: str) -> None:
        CoordinatorEntity.__init__(self, coordinator)
        _LuxDeviceMixin.__init__(self, entry_id, host)
        self._client = client
        self._party_task: asyncio.Task | None = None
        self._party_active: bool = False
        self._attr_unique_id = f"{entry_id}_ww_mode"

    @property
    def current_option(self) -> str | None:
        mode = self.coordinator.data.get("ModusWW")

        if self._party_active and mode == WW_MODE_TO_CODE["Auto"]:
            self._party_active = False
        if self._party_active:
            return "Party"

        return CODE_TO_WW_MODE.get(mode, "Auto")

    async def async_select_option(self, option: str) -> None:
        if option not in WW_OPTIONS:
            return

        mode_code = WW_MODE_TO_CODE[option]
        _LOGGER.debug("WW select requested: %s (%s)", option, mode_code)

        if option == "Party":
            await self._activate_party()
            return

        await self._cancel_party()
        await self._set_mode(mode_code)

    async def _set_mode(self, mode_code: int) -> None:
        await self.coordinator.async_run_write(self._client.set_mode_ww(mode_code), cooldown_s=2.0)
        await self.coordinator.async_request_refresh()
        self.async_write_ha_state()

    async def _activate_party(self) -> None:
        if self._party_task:
            self._party_task.cancel()

        self._party_active = True
        await self._set_mode(WW_MODE_TO_CODE["Party"])
        self._party_task = asyncio.create_task(self._party_timeout())

    async def _cancel_party(self) -> None:
        if self._party_task:
            self._party_task.cancel()
            self._party_task = None
        self._party_active = False
        _LOGGER.debug("WW Party cancelled (task)")

    async def _party_timeout(self) -> None:
        try:
            await asyncio.sleep(2 * 60 * 60)
            self._party_active = False
            await self._set_mode(WW_MODE_TO_CODE["Auto"])
        except asyncio.CancelledError:
            return


class LuxtronikHeatingModeSelect(_LuxDeviceMixin, CoordinatorEntity[LuxtronikCoordinator], SelectEntity):
    _attr_name = "Wärmepumpe Modus Heizung"
    _attr_icon = "mdi:radiator"
    _attr_options = HEATING_OPTIONS

    def __init__(self, coordinator: LuxtronikCoordinator, client: LuxtronikClient, entry_id: str, host: str) -> None:
        CoordinatorEntity.__init__(self, coordinator)
        _LuxDeviceMixin.__init__(self, entry_id, host)
        self._client = client
        self._attr_unique_id = f"{entry_id}_heating_mode"

    @property
    def current_option(self) -> str | None:
        mode = self.coordinator.data.get("ModusHeizung")
        return CODE_TO_HEATING_MODE.get(mode, "Auto")

    async def async_select_option(self, option: str) -> None:
        if option not in HEATING_OPTIONS:
            return

        mode_code = HEATING_MODE_TO_CODE[option]
        _LOGGER.debug("Heating select requested: %s (%s)", option, mode_code)

        await self.coordinator.async_run_write(self._client.set_mode_heating(mode_code), cooldown_s=2.0)
        await self.coordinator.async_request_refresh()
        self.async_write_ha_state()
