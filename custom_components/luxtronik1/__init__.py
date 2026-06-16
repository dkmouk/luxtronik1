from __future__ import annotations

import logging
#logging.getLogger(__name__).warning("🔥 LUXTRONIK1 INIT GELADEN 🔥")

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, CONF_HOST, CONF_PORT, CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
from .protocol import LuxtronikClient, LuxtronikConnectionInfo
from .coordinator import LuxtronikCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["sensor", "binary_sensor", "number", "select"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Luxtronik1 from a config entry."""

    host = entry.data[CONF_HOST]
    port = entry.data[CONF_PORT]
    scan_interval = entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)

    _LOGGER.info("Setting up Luxtronik1 at %s:%s", host, port)

    client = LuxtronikClient(
        LuxtronikConnectionInfo(
            host=host,
            port=port,
        )
    )

    coordinator = LuxtronikCoordinator(
        hass=hass,
        client=client,
        scan_interval=scan_interval,
    )


    # Initiale Daten holen (wichtig für Entities)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {
        "client": client,
        "coordinator": coordinator,
        # Party-Timer nur für Warmwasser
        "ww_party_cancel": None,
    }

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Luxtronik1 config entry."""

    data = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if not data:
        return True

    _LOGGER.info("Unloading Luxtronik1")

    # Party-Timer sauber abbrechen
    cancel = data.get("ww_party_cancel")
    if cancel:
        cancel()
        data["ww_party_cancel"] = None

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    # TCP-Verbindung sauber schließen
    try:
        await data["client"].close()
    except Exception as err:
        _LOGGER.debug("Error closing Luxtronik connection: %s", err)

    hass.data[DOMAIN].pop(entry.entry_id, None)

    return unload_ok
