from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

from homeassistant.components.number import NumberEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_HOST, DOMAIN
from .coordinator import LuxtronikCoordinator
from .protocol import LuxtronikClient, LuxtronikProtocolError

_LOGGER = logging.getLogger(__name__)


NUMBER_DEFS = [
    {
        "name": "Warmwassertemperatur SOLL",
        "key": "WW_TARGET",
        "unique": "ww_target",
        "icon": "mdi:water-thermometer",
        "min": 30.0,
        "max": 65.0,
        "step": 0.5,
        "setter": lambda client, value: client.set_ww_target(value),
    },
    {
        "name": "Hysterese Brauchwasser SOLL",
        "key": "HystBW",
        "unique": "hyst_bw",
        "icon": "mdi:water-sync",
        "min": 1.0,
        "max": 30.0,
        "step": 0.5,
        "setter": lambda client, value: client.set_hyst_bw(value),
    },
    {
        "name": "Hysterese Heizkreis SOLL",
        "key": "HystHK",
        "unique": "hyst_hk",
        "icon": "mdi:radiator",
        "min": 0.5,
        "max": 3.0,
        "step": 0.5,
        "setter": lambda client, value: client.set_hyst_hk(value),
    },
    {
        "name": "Heizkurve Soll-Abweichung Ruecklauf",
        "key": "AbwRLs",
        "unique": "abw_rls",
        "icon": "mdi:tune-vertical",
        "min": -5.5,
        "max": 5.5,
        "step": 0.5,
        "setter": lambda client, value: client.set_heating_curve_value(2, value, "AbwRLs"),
    },
    {
        "name": "Heizkurve Endpunkt",
        "key": "EndpunktHK",
        "unique": "endpunkt_hk",
        "icon": "mdi:chart-line",
        "min": 20.0,
        "max": 70.0,
        "step": 0.5,
        "setter": lambda client, value: client.set_heating_curve_value(3, value, "EndpunktHK"),
    },
    {
        "name": "Heizkurve Parallelverschiebung",
        "key": "ParaVHK",
        "unique": "para_v_hk",
        "icon": "mdi:arrow-up-down",
        "min": 5.0,
        "max": 35.0,
        "step": 0.5,
        "setter": lambda client, value: client.set_heating_curve_value(4, value, "ParaVHK"),
    },
    {
        "name": "Heizkurve Nachtabsenkung",
        "key": "NachtAbs",
        "unique": "nacht_abs",
        "icon": "mdi:weather-night",
        "min": -15.0,
        "max": 0.0,
        "step": 0.5,
        "setter": lambda client, value: client.set_heating_curve_value(5, value, "NachtAbs"),
    },
]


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
        [LuxtronikNumber(coordinator, client, entry.entry_id, host, definition) for definition in NUMBER_DEFS]
    )


class LuxtronikNumber(CoordinatorEntity[LuxtronikCoordinator], NumberEntity):
    def __init__(
        self,
        coordinator: LuxtronikCoordinator,
        client: LuxtronikClient,
        entry_id: str,
        host: str,
        definition: dict,
    ) -> None:
        super().__init__(coordinator)
        self._client = client
        self._entry_id = entry_id
        self._host = host
        self._key = definition["key"]
        self._setter: Callable[[LuxtronikClient, float], Awaitable[list[str]]] = definition["setter"]
        self._attr_name = definition["name"]
        self._attr_unique_id = f"{entry_id}_{definition['unique']}"
        self._attr_icon = definition["icon"]
        self._attr_unit_of_measurement = "°C"
        self._attr_native_min_value = definition["min"]
        self._attr_native_max_value = definition["max"]
        self._attr_native_step = definition["step"]

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry_id)},
            name="Waermepumpe",
            manufacturer="Luxtronik",
            model="Luxtronik 1",
        )

    @property
    def native_value(self) -> float | None:
        return self.coordinator.data.get(self._key)

    async def async_set_native_value(self, value: float) -> None:
        _LOGGER.debug("%s set requested: %.1f", self._key, value)
        try:
            await self.coordinator.async_run_write(self._setter(self._client, value), cooldown_s=2.0)
        except LuxtronikProtocolError as exc:
            raise HomeAssistantError(str(exc)) from exc
        await self.coordinator.async_request_refresh()
        self.async_write_ha_state()
