from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any, Dict, List, Optional

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .protocol import LuxtronikClient

_LOGGER = logging.getLogger(__name__)


ERROR_CODES = {
    "11": "kein Fehler",
    "701": "Niederdruckstoerung",
    "702": "Niederdrucksperre",
    "703": "Frostschutz",
    "704": "Heissgasstoerung",
    "705": "Motorschutz VEN",
    "706": "",
    "707": "Codierung WP",
    "708": "Fuehler Ruecklauf",
    "709": "Fuehler Vorlauf",
    "710": "Fuehler Heissgas",
    "711": "Fuehler Aussentemp.",
    "712": "Fuehler Brauchwasser",
    "713": "Fuehler WQ-Ein",
    "714": "Heissgas BW",
    "715": "Hochdruck-Abschalt.",
    "716": "Hochdruckstoerung",
    "717": "Durchfluss-WQ",
    "718": "Max. Aussentemp.",
    "719": "Min. Aussentemp.",
    "720": "WQ-Temperatur",
    "721": "Niederdruckabschaltung",
    "722": "Tempdiff Heizwasser",
    "723": "Tempdiff Brauchw.",
    "724": "Tempdiff Abtauen",
    "725": "Anlagefehler BW",
    "726": "Fuehler Mischkreis 1",
    "727": "Soledruck",
    "728": "Fuehler WQ-Aus",
    "729": "Drehfeldfehler",
    "730": "Leistung Ausheizen",
    "731": "",
    "732": "Stoerung Kuehlung",
    "733": "Stoerung Anode",
    "734": "Stoerung Anode",
    "735": "Fuehler Ext. En",
    "736": "Fuehler Solarkollektor",
    "737": "Fuehler Solarspeicher",
    "738": "Fuehler Mischkreis2",
    "739": "CAN-Fehler: WP fehlt",
    "740": "CAN-Fehler: Timeout",
    "741": "CAN-Fehler: Bus off",
    "742": "CAN-Fehler: Daten",
    "743": "CAN-Fehler: Adresse",
    "744": "",
    "745": "Modem-Fehler",
}

SHUTOFF_CODES = {
    "010": "weniger Waerme,",
    "001": "Waermepumpenstoerung,",
    "002": "Anlagenstoerung,",
}


class LuxtronikCoordinator(DataUpdateCoordinator[Dict[str, Any]]):
    def __init__(
        self,
        hass: HomeAssistant,
        client: LuxtronikClient,
        scan_interval: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name="Luxtronik1 Coordinator",
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client

        # One shared lock for ALL IO (read/write) to avoid parallel TCP access
        self._io_lock = asyncio.Lock()

        # Cooldown handling after writes
        self._write_cooldown_until: float = 0.0

        # For "last run duration" calculation
        self._prev_wpseit: int | None = None
        self._prev_wp_total: int | None = None
        self._wpseit_current: int = 0
        self._wpseit_last: int | None = None

    # ------------------------------------------------------------------
    # Cooldown API (used by select.py / number.py)
    # ------------------------------------------------------------------
    def notify_write_happened(self, seconds: float = 2.0) -> None:
        """Tell the coordinator to pause reads for a short time after a write."""
        now = asyncio.get_running_loop().time()
        self._write_cooldown_until = max(self._write_cooldown_until, now + seconds)

    async def _apply_write_cooldown(self) -> None:
        """Wait until the cooldown window has passed."""
        now = asyncio.get_running_loop().time()
        if self._write_cooldown_until > now:
            await asyncio.sleep(self._write_cooldown_until - now)

    async def async_run_write(self, write_coro, cooldown_s: float = 2.0) -> Any:
        """
        Run a write coroutine exclusively (no parallel reads/writes).
        Important: we do NOT call async_request_refresh while holding the lock
        to avoid deadlocks.
        """
        async with self._io_lock:
            self.notify_write_happened(cooldown_s)
            result = await write_coro
            # tiny settle time so the device finishes writing cleanly
            await asyncio.sleep(0.05)
            return result

    async def async_run_read(self, read_coro) -> Any:
        """Run a read coroutine exclusively (no parallel reads/writes)."""
        async with self._io_lock:
            await self._apply_write_cooldown()
            return await read_coro

    # ------------------------------------------------------------------
    # Robust read helper
    # ------------------------------------------------------------------
    async def _safe_read(self, dataset: int, prefix: str) -> List[str]:
        max_attempts = 4 if dataset in (1450, 2100, 3501) else 2

        lines: List[str] = []
        for attempt in range(1, max_attempts + 1):
            lines = await self.client.read_dataset(dataset)

            if self._looks_valid(lines, dataset, prefix):
                return lines

            if any(l.startswith("779;") for l in lines):
                _LOGGER.debug(
                    "READ %s stuck in 779 context → retry (attempt %s/%s)",
                    dataset,
                    attempt,
                    max_attempts,
                )
                await asyncio.sleep(0.4)
                continue

            _LOGGER.debug(
                "READ %s unexpected/empty response → retry (attempt %s/%s)",
                dataset,
                attempt,
                max_attempts,
            )
            await asyncio.sleep(0.2)

        return lines

    @staticmethod
    def _looks_valid(lines: List[str], dataset: int, prefix: str) -> bool:
        if not lines:
            return False
        return any(
            l == str(dataset) or l.startswith(prefix) or l.startswith(f"{dataset};")
            for l in lines
        )


    # ------------------------------------------------------------------
    # Parser: 1700 / 1100 → Keys for state of the whole system
    # ------------------------------------------------------------------
    
    def _parse_1700_system_state(self, lines: list[str]) -> dict[str, Any]:
        data: dict[str, Any] = {}

        STATE_MAP = {
        0: "Heizung",
        1: "Warmwasser",
        2: "Schwimmbad",
        3: "EVU-Sperre",
        4: "Abtauen",
        5: "Bereitschaft",
        }
        
        line = next((l for l in lines if l.startswith("1700;")), None)
        if not line:
            return data

        parts = line.split(";")
        if len(parts) > 5:
            try:            
                code = int(parts[5])
                data["SYS_STATE"] = code
                data["SYS_STATE_TEXT"] = STATE_MAP.get(code, f"Unbekannt ({code})")
            except Exception:
                pass

        return data

    
    # ------------------------------------------------------------------
    # Parser: 1800 / 1100 → Keys for sensor.py (AUT/BWi/...)
    # ------------------------------------------------------------------
    @staticmethod
    def _to_float10(s: str) -> Optional[float]:
        try:
            return int(s) / 10.0
        except Exception:
            return None

    def _parse_1800_to_sensor_keys(self, lines: List[str]) -> Dict[str, Any]:
        data: Dict[str, Any] = {}

        # Your output contains the measurement values in the 1100 line.
        line = next((l for l in lines if l.startswith("1100;")), None)

        # Fallback: some firmwares provide values in 1800;... (ignore "1800;8" marker lines)
        if not line:
            line = next((l for l in lines if l.startswith("1800;") and l.count(";") >= 3), None)

        if not line:
            return data

        parts = line.split(";")
        vals = parts[2:]  # 1100;<count>;<v1>... OR 1800;<count>;<v1>...

        if len(vals) >= 9:
            data["VL"] = self._to_float10(vals[0])
            data["RL"] = self._to_float10(vals[1])
            data["RLs"] = self._to_float10(vals[2])
            data["HG"] = self._to_float10(vals[3])
            data["AUT"] = self._to_float10(vals[4])
            data["BWi"] = self._to_float10(vals[5])
            data["BWs"] = self._to_float10(vals[6])
            data["WQe"] = self._to_float10(vals[7])
            data["WQa"] = self._to_float10(vals[8])

        return data

    @staticmethod
    def _parts(lines: List[str], dataset: int) -> list[str] | None:
        prefix = f"{dataset};"
        line = next((l for l in lines if l.startswith(prefix)), None)
        return line.split(";") if line else None

    @staticmethod
    def _int_at(parts: list[str] | None, index: int) -> int | None:
        if not parts or len(parts) <= index:
            return None
        try:
            return int(parts[index])
        except Exception:
            return None

    @staticmethod
    def _bool_at(parts: list[str] | None, index: int) -> bool | None:
        value = LuxtronikCoordinator._int_at(parts, index)
        return None if value is None else bool(value)

    @staticmethod
    def _time3(parts: list[str] | None, index: int) -> int | None:
        h = LuxtronikCoordinator._int_at(parts, index)
        m = LuxtronikCoordinator._int_at(parts, index + 1)
        s = LuxtronikCoordinator._int_at(parts, index + 2)
        if h is None or m is None or s is None:
            return None
        return h * 3600 + m * 60 + s

    @staticmethod
    def _time2(parts: list[str] | None, index: int) -> int | None:
        m = LuxtronikCoordinator._int_at(parts, index)
        s = LuxtronikCoordinator._int_at(parts, index + 1)
        if m is None or s is None:
            return None
        return m * 60 + s

    @staticmethod
    def _format_event_line(line: str, code_map: dict[str, str], fallback_prefix: str) -> str:
        parts = line.split(";")
        if len(parts) <= 8:
            return line

        code = parts[3]
        text = code_map.get(code, f"{fallback_prefix} {code}")
        timestamp = (
            f"{parts[4].zfill(2)}.{parts[5].zfill(2)}.{parts[6].zfill(2)}, "
            f"{parts[7].zfill(2)}:{parts[8].zfill(2)}"
        )
        return f"{text} {timestamp}".strip()

    def _parse_1800_iobroker_keys(self, lines: List[str]) -> Dict[str, Any]:
        data: Dict[str, Any] = {}

        temps = self._parts(lines, 1100)
        temp_map = {
            "VL": 2, "RL": 3, "RLs": 4, "HG": 5, "AUT": 6, "BWi": 7,
            "BWs": 8, "WQe": 9, "WQa": 10, "MK1VLi": 11, "MK1VLs": 12, "RS": 13,
        }
        for key, index in temp_map.items():
            value = self._int_at(temps, index)
            if value is not None:
                data[key] = value / 10.0

        inputs = self._parts(lines, 1200)
        for key, index in {
            "ASD": 2, "EVU": 3, "HD": 4, "MOT": 5, "ND": 6, "PEX": 7,
        }.items():
            value = self._bool_at(inputs, index)
            if value is not None:
                data[key] = value

        outputs = self._parts(lines, 1300)
        for key, index in {
            "Abtauventil": 2,
            "Brauchwarmwasserumwaelzpumpe": 3,
            "Fussbodenheizungsumwaelzpumpe": 4,
            "Heizungsumwaelzpumpe": 5,
            "Mischer_1_Auf": 6,
            "Mischer_1_Zu": 7,
            "Ventilation_des_Waermepumpengehaeuses": 8,
            "Ventilator_Brunnen_oder_Soleumwaelzpumpe": 9,
            "Verdichter_1_in_Waermepumpe": 10,
            "Verdichter_2_in_Waermepumpe": 11,
            "Zusatzumwaelzpumpe_Zirkulationspumpe": 12,
            "Zweiter_Waermeerzeuger_1": 13,
            "Zweiter_Waermeerzeuger_2_Sammelstoerung": 14,
        }.items():
            value = self._bool_at(outputs, index)
            if value is not None:
                data[key] = value

        timers = self._parts(lines, 1400)
        for key, value in {
            "WPseit": self._time3(timers, 2),
            "ZWE1seit": self._time3(timers, 5),
            "ZWE2seit": self._time3(timers, 8),
            "Netzeinv": self._int_at(timers, 11),
            "SSPstand": self._time2(timers, 12),
            "SSPverz": self._time2(timers, 14),
            "VDstand": self._time3(timers, 16),
            "HRM": self._time3(timers, 19),
            "HRW": self._time3(timers, 22),
            "TDIseit": self._time3(timers, 25),
            "BWsperre": self._time3(timers, 28),
        }.items():
            if value is not None:
                data[key] = value

        hours = self._parts(lines, 1450)
        for key, index in {
            "VD1": 2, "Imp1": 3, "AvVD1": 4, "VD2": 5, "Imp2": 6,
            "AvVD2": 7, "ZWE1": 8, "ZWE2": 9, "WP": 10,
        }.items():
            value = self._int_at(hours, index)
            if value is not None:
                data[key] = value

        status = self._parts(lines, 1700)
        if status:
            for key, index in {"WPtyp": 2, "SW": 3, "BivStufe": 4, "ANL": 5}.items():
                if len(status) > index:
                    data[key] = status[index]
            try:
                code = int(status[5])
                data["SYS_STATE"] = code
                data["SYS_STATE_TEXT"] = {
                    0: "Heizung", 1: "Warmwasser", 2: "Schwimmbad",
                    3: "EVU-Sperre", 4: "Abtauen", 5: "Bereitschaft",
                }.get(code, f"Unbekannt ({code})")
            except Exception:
                pass

        for i in range(1, 6):
            err_index = 7 + i
            off_index = 14 + i
            if len(lines) > err_index:
                data[f"Fehler_{6 - i}"] = self._format_event_line(
                    lines[err_index], ERROR_CODES, "Fehler"
                )
            if len(lines) > off_index:
                data[f"Abschaltung_{6 - i}"] = self._format_event_line(
                    lines[off_index], SHUTOFF_CODES, "Abschaltung"
                )

        return data

    # ------------------------------------------------------------------
    # Parser: 2100 → HystHK/HystBW
    # ------------------------------------------------------------------
    def _parse_2100(self, lines: List[str]) -> Dict[str, Any]:
        data: Dict[str, Any] = {}

        full = next((l for l in lines if l.startswith("2100;")), None)
        if not full:
            return data

        arr = full.split(";")

        for key, index in {
            "RLBegr": 2,
            "HystHK": 3,
            "TRErhMax": 4,
            "Freig2VD": 5,
            "FreigZWE": 6,
            "T_Luftabt": 7,
            "TDIsoll": 8,
            "HystBW": 9,
            "VL2VDBW": 10,
            "TAussenMax": 11,
            "TAussenMin": 12,
            "TWQMin": 13,
            "THGMax": 14,
            "TLAbtEnde": 15,
            "AbsenkBis": 16,
            "VLmax": 17,
        }.items():
            if len(arr) <= index:
                continue
            try:
                data[key] = int(arr[index]) / 10.0
            except Exception:
                pass

        return data

    # ------------------------------------------------------------------
    # Parser: 1450 → WPseit/Imp1/WP
    # ------------------------------------------------------------------
    def _parse_3400(self, lines: List[str]) -> Dict[str, Any]:
        data: Dict[str, Any] = {}

        full = next((l for l in lines if l.startswith("3400;")), None)
        if not full:
            return data

        arr = full.split(";")
        for key, index in {
            "AbwRLs": 2,
            "EndpunktHK": 3,
            "ParaVHK": 4,
            "NachtAbs": 5,
        }.items():
            if len(arr) <= index:
                continue
            try:
                data[key] = int(arr[index]) / 10.0
            except Exception:
                pass

        return data

    def _parse_1450(self, lines: List[str]) -> Dict[str, Any]:
        data: Dict[str, Any] = {}
        line = next((l for l in lines if l.startswith("1450;")), None)
        if not line:
            return data

        parts = line.split(";")
        try:
            # 1450;9;<WP_total_seconds>;...;...;...
            if len(parts) > 2:
                data["WP"] = int(parts[2])   # Gesamtbetriebszeit (Sekunden)

            # Bei dir: parts[3] = Impulse (so wie du sagst)
            if len(parts) > 3:
                data["Imp1"] = int(parts[3])

            # Optional: wenn du es später mal brauchst:
            # if len(parts) > 4:
            #     data["Verdichter_avg"] = int(parts[4])

        except Exception:
            pass

        return data


    # ------------------------------------------------------------------
    # Main update loop
    # ------------------------------------------------------------------
    async def _async_update_data(self) -> Dict[str, Any]:
        # Serialize ALL IO against writes
        async with self._io_lock:
            await self._apply_write_cooldown()

            try:
                # Preserve previous values to avoid transient unknowns
                data: Dict[str, Any] = dict(self.data or {})

                # ---- Temperaturen / Status ----
                lines_1800 = await self._safe_read(1800, "1800;")
                data.update(self._parse_1800_to_sensor_keys(lines_1800))
                data.update(self._parse_1800_iobroker_keys(lines_1800))
                data.update(self._parse_1700_system_state(lines_1800))

                # ---- Heating mode (read 3405) ----
                lines_3405 = await self._safe_read(3405, "3405;")
                hv = self.client._parse_single_value(lines_3405, "3405;")
                if hv is not None:
                    data["ModusHeizung"] = int(hv)

                # ---- WW mode (read 2501) ----
                #lines_2501 = await self._safe_read(2501, "2501;")
                #ww = self.client._parse_single_value(lines_2501, "2501;")
                #if ww is not None:
                #    data["ModusWW"] = int(ww)

                # ---- WW mode (read 3505) ----
                lines_3505 = await self._safe_read(3505, "3505;")
                ww_mode = self.client._parse_single_value(lines_3505, "3505;")
                if ww_mode is not None:
                    data["ModusWW"] = int(ww_mode)

                # ---- WW target (read 3501;1;x10) ----
                lines_3501 = await self._safe_read(3501, "3501;")
                ww_10 = self.client._parse_single_value(lines_3501, "3501;")
                if ww_10 is not None:
                    data["WW_TARGET"] = int(ww_10) / 10.0

                # ---- Parameters (2100) ----
                lines_2100 = await self._safe_read(2100, "2100;")
                data.update(self._parse_2100(lines_2100))

                # ---- Heating curve (3400) ----
                lines_3400 = await self._safe_read(3400, "3400;")
                data.update(self._parse_3400(lines_3400))

                # ---- Runtime (1450) ----
                lines_1450 = await self._safe_read(1450, "1450;")
                data.update(self._parse_1450(lines_1450))

                wpseit = data.get("WPseit")
                if isinstance(wpseit, int):
                    if wpseit == 0 and self._prev_wpseit and self._prev_wpseit > 0:
                        self._wpseit_last = self._prev_wpseit
                    self._prev_wpseit = wpseit
                    if self._wpseit_last is not None:
                        data["WPseitlast"] = self._wpseit_last

                return data

            except Exception as err:
                raise UpdateFailed(f"Luxtronik update failed: {err}") from err
