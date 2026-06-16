from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_HOST, DOMAIN
from .coordinator import LuxtronikCoordinator

BINARY_SENSORS = [
    ("Eingang ASD", "ASD"),
    ("Eingang EVU", "EVU"),
    ("Eingang HD", "HD"),
    ("Eingang MOT", "MOT"),
    ("Eingang ND", "ND"),
    ("Eingang PEX", "PEX"),
    ("Abtauventil", "Abtauventil"),
    ("Brauchwarmwasserumwaelzpumpe", "Brauchwarmwasserumwaelzpumpe"),
    ("Fussbodenheizungsumwaelzpumpe", "Fussbodenheizungsumwaelzpumpe"),
    ("Heizungsumwaelzpumpe", "Heizungsumwaelzpumpe"),
    ("Mischer 1 Auf", "Mischer_1_Auf"),
    ("Mischer 1 Zu", "Mischer_1_Zu"),
    ("Ventilation Waermepumpengehaeuse", "Ventilation_des_Waermepumpengehaeuses"),
    ("Ventilator Brunnen oder Soleumwaelzpumpe", "Ventilator_Brunnen_oder_Soleumwaelzpumpe"),
    ("Verdichter 1 in Waermepumpe", "Verdichter_1_in_Waermepumpe"),
    ("Verdichter 2 in Waermepumpe", "Verdichter_2_in_Waermepumpe"),
    ("Zusatzumwaelzpumpe Zirkulationspumpe", "Zusatzumwaelzpumpe_Zirkulationspumpe"),
    ("Zweiter Waermeerzeuger 1", "Zweiter_Waermeerzeuger_1"),
    ("Zweiter Waermeerzeuger 2 Sammelstoerung", "Zweiter_Waermeerzeuger_2_Sammelstoerung"),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: LuxtronikCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    host = entry.data.get(CONF_HOST, "unknown")
    async_add_entities(
        [
            LuxtronikBinarySensor(coordinator, entry.entry_id, host, name, key)
            for name, key in BINARY_SENSORS
        ]
    )


class LuxtronikBinarySensor(CoordinatorEntity[LuxtronikCoordinator], BinarySensorEntity):
    def __init__(
        self,
        coordinator: LuxtronikCoordinator,
        entry_id: str,
        host: str,
        name: str,
        key: str,
    ) -> None:
        super().__init__(coordinator)
        self._entry_id = entry_id
        self._host = host
        self._key = key
        self._attr_name = name
        self._attr_unique_id = f"{entry_id}_{key}"

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry_id)},
            name="Waermepumpe",
            manufacturer="Luxtronik",
            model="Luxtronik 1",
        )

    @property
    def is_on(self) -> bool | None:
        value = self.coordinator.data.get(self._key)
        return value if isinstance(value, bool) else None
