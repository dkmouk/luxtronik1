from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_HOST, DOMAIN
from .coordinator import LuxtronikCoordinator

SENSORS = [
    ("Aussentemperatur", "AUT", "°C"),
    ("Warmwasser IST", "BWi", "°C"),
    ("Warmwasser SOLL", "BWs", "°C"),
    ("Ruecklauf IST", "RL", "°C"),
    ("Ruecklauf SOLL", "RLs", "°C"),
    ("Vorlauf", "VL", "°C"),
    ("Waermequelle Eintritt", "WQe", "°C"),
    ("Waermequelle Austritt", "WQa", "°C"),
    ("Mischkreis 1 Vorlauf IST", "MK1VLi", "°C"),
    ("Mischkreis 1 Vorlauf SOLL", "MK1VLs", "°C"),
    ("Raumstation", "RS", "°C"),
    ("Heissgas", "HG", "°C"),
    ("Waermepumpe laeuft seit", "WPseit", "s"),
    ("Waermepumpe letzte Laufzeit", "WPseitlast", "s"),
    ("ZWE 1 laeuft seit", "ZWE1seit", "s"),
    ("ZWE 2 laeuft seit", "ZWE2seit", "s"),
    ("Netzeinschaltverzoegerung", "Netzeinv", "s"),
    ("Schaltspielsperre Stand", "SSPstand", "s"),
    ("Schaltspielsperre Verzoegerung", "SSPverz", "s"),
    ("Verdichter Standzeit", "VDstand", "s"),
    ("Heizungsregler Mehr Zeit", "HRM", "s"),
    ("Heizungsregler Weniger Zeit", "HRW", "s"),
    ("Thermische Desinfektion laeuft seit", "TDIseit", "s"),
    ("Warmwasser Sperre", "BWsperre", "s"),
    ("Betriebsstunden Verdichter 1", "VD1", "s"),
    ("Impulse Verdichter 1", "Imp1", None),
    ("Durchschnitt Verdichter 1", "AvVD1", "s"),
    ("Betriebsstunden Verdichter 2", "VD2", "s"),
    ("Impulse Verdichter 2", "Imp2", None),
    ("Durchschnitt Verdichter 2", "AvVD2", "s"),
    ("Betriebsstunden ZWE 1", "ZWE1", "s"),
    ("Betriebsstunden ZWE 2", "ZWE2", "s"),
    ("Betriebsstunden Waermepumpe", "WP", "s"),
    ("Gesamtanlage Status", "SYS_STATE", None),
    ("Gesamtanlage Status Text", "SYS_STATE_TEXT", None),
    ("Waermepumpentyp", "WPtyp", None),
    ("Software-Version", "SW", None),
    ("Bivalenzstufe", "BivStufe", None),
    ("Anlagenstatus", "ANL", None),
    ("Fehler 1", "Fehler_1", None),
    ("Fehler 2", "Fehler_2", None),
    ("Fehler 3", "Fehler_3", None),
    ("Fehler 4", "Fehler_4", None),
    ("Fehler 5", "Fehler_5", None),
    ("Abschaltung 1", "Abschaltung_1", None),
    ("Abschaltung 2", "Abschaltung_2", None),
    ("Abschaltung 3", "Abschaltung_3", None),
    ("Abschaltung 4", "Abschaltung_4", None),
    ("Abschaltung 5", "Abschaltung_5", None),
    ("Ruecklauf Begrenzung", "RLBegr", "°C"),
    ("Hysterese HR", "HystHK", "°C"),
    ("Ruecklauferhoehung maximal", "TRErhMax", "°C"),
    ("Freigabe 2. Verdichter", "Freig2VD", "°C"),
    ("Freigabe ZWE", "FreigZWE", "°C"),
    ("Temperatur Luftabtauung", "T_Luftabt", "°C"),
    ("Solltemperatur thermische Desinfektion", "TDIsoll", "°C"),
    ("Hysterese BW", "HystBW", "°C"),
    ("VL 2. Verdichter BW", "VL2VDBW", "°C"),
    ("Maximale Aussentemperatur", "TAussenMax", "°C"),
    ("Minimale Aussentemperatur", "TAussenMin", "°C"),
    ("Minimale Waermequellentemperatur", "TWQMin", "°C"),
    ("Maximale Heissgastemperatur", "THGMax", "°C"),
    ("Temperatur Luftabtauung Ende", "TLAbtEnde", "°C"),
    ("Maximale Absenkung", "AbsenkBis", "°C"),
    ("Maximale Vorlauftemperatur", "VLmax", "°C"),
    ("Heizkurve Soll-Abweichung Ruecklauf", "AbwRLs", "°C"),
    ("Heizkurve Endpunkt", "EndpunktHK", "°C"),
    ("Heizkurve Parallelverschiebung", "ParaVHK", "°C"),
    ("Heizkurve Nachtabsenkung", "NachtAbs", "°C"),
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
            LuxtronikSensor(
                coordinator=coordinator,
                entry_id=entry.entry_id,
                host=host,
                name=name,
                key=key,
                unit=unit,
            )
            for name, key, unit in SENSORS
        ]
    )


class LuxtronikSensor(CoordinatorEntity[LuxtronikCoordinator], SensorEntity, RestoreEntity):
    """Luxtronik sensor entity with device grouping and optional restore."""

    _RESTORE_KEYS = {"WPseitlast"}

    def __init__(
        self,
        coordinator: LuxtronikCoordinator,
        entry_id: str,
        host: str,
        name: str,
        key: str,
        unit: str | None,
    ) -> None:
        super().__init__(coordinator)
        self._entry_id = entry_id
        self._host = host
        self._key = key
        self._attr_name = name
        self._attr_native_unit_of_measurement = unit
        self._attr_unique_id = f"{entry_id}_{key}"
        self._restored_value = None

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry_id)},
            name="Waermepumpe",
            manufacturer="Luxtronik",
            model="Luxtronik 1",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()

        if self._key not in self._RESTORE_KEYS:
            return

        if self.coordinator.data.get(self._key) is not None:
            return

        last = await self.async_get_last_state()
        if not last or last.state in (None, "unknown", "unavailable"):
            return

        try:
            self._restored_value = int(float(last.state))
        except (ValueError, TypeError):
            self._restored_value = last.state

    @property
    def native_value(self):
        value = self.coordinator.data.get(self._key)
        if value is None and self._key in self._RESTORE_KEYS:
            return self._restored_value
        return value
