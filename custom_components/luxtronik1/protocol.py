from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import List, Optional

_LOGGER = logging.getLogger(__name__)


@dataclass
class LuxtronikConnectionInfo:
    host: str
    port: int


def _to_int(v: str) -> Optional[int]:
    try:
        return int(v)
    except Exception:
        return None


def _to_float10(v: str) -> Optional[float]:
    try:
        return int(v) / 10.0
    except Exception:
        return None


class LuxtronikProtocolError(Exception):
    pass


class LuxtronikClient:
    """
    Robust Luxtronik TCP client (RS232->LAN)

    Key points for your gateway:
    - DO NOT rely on "780" (ioBroker doesn't use it; your gateway seems to ignore it)
    - If we see "779", run the ioBroker-style comm-fix via dataset 3401;0 then retry
    - READ: discard stale buffered lines until dataset start marker, then collect until short idle timeout
    - WRITE: never raise on missing terminator; timeout returns partial lines
    """

    def __init__(
        self,
        conn: LuxtronikConnectionInfo,
        timeout: float = 10.0,
        write_timeout: float = 20.0,
        read_idle_timeout: float = 0.35,
    ) -> None:
        self._conn = conn
        self._timeout = timeout
        self._write_timeout = write_timeout
        self._read_idle_timeout = read_idle_timeout
        self._lock = asyncio.Lock()

    async def _open(self) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        return await asyncio.wait_for(
            asyncio.open_connection(self._conn.host, self._conn.port),
            timeout=self._timeout,
        )

    async def close(self) -> None:
        """Compatibility hook for Home Assistant unload."""
        return None

    # -------------------------------------------------------
    # 779-context detection + ioBroker comm-fix (3401;0)
    # -------------------------------------------------------

    @staticmethod
    def _has_779(lines: List[str]) -> bool:
        return any(isinstance(l, str) and "779" in l for l in lines)

    async def _comm_fix_3401_nolock(self) -> None:
        """
        ioBroker strategy on "779":
        send:
          3401
          3401;0
          999
        then close when "993\\r\\n999" appears (or after short timeout)
        """
        try:
            reader, writer = await self._open()
            datastr = ""
            try:
                writer.write(b"3401\r\n")
                await writer.drain()
                await asyncio.sleep(0.10)

                writer.write(b"3401;0\r\n")
                await writer.drain()
                await asyncio.sleep(0.10)

                writer.write(b"999\r\n")
                await writer.drain()

                # best-effort: read a bit so the gateway clears its state
                deadline = asyncio.get_running_loop().time() + 2.0
                while asyncio.get_running_loop().time() < deadline:
                    try:
                        chunk = await asyncio.wait_for(reader.read(4096), timeout=0.3)
                    except asyncio.TimeoutError:
                        break
                    if not chunk:
                        break
                    datastr += chunk.decode(errors="ignore")
                    if "993\r\n999" in datastr:
                        break

            finally:
                writer.close()
                try:
                    await writer.wait_closed()
                except Exception:
                    pass

            _LOGGER.debug("COMM-FIX 3401 done, raw=%s", datastr.replace("\r", "\\r").replace("\n", "\\n"))

        except Exception as e:
            _LOGGER.debug("COMM-FIX 3401 failed (ignored): %s", e)

    # -------------------------------------------------------
    # READ (buffer-safe + auto-fix on 779)
    # -------------------------------------------------------

    async def read_dataset(self, dataset_id: int) -> List[str]:
        async with self._lock:
            return await self._read_dataset_nolock(dataset_id, _retry=True)

    async def _read_dataset_nolock(self, dataset_id: int, _retry: bool = True) -> List[str]:
        start_markers = {str(dataset_id), f"{dataset_id};"}
        in_block = False
        collected: List[str] = []
        buf = ""

        reader, writer = await self._open()
        try:
            writer.write(f"{dataset_id}\r\n".encode("ascii"))
            await writer.drain()

            deadline = asyncio.get_running_loop().time() + self._timeout

            while True:
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    break

                try:
                    chunk = await asyncio.wait_for(
                        reader.read(4096),
                        timeout=min(self._read_idle_timeout, remaining),
                    )
                except asyncio.TimeoutError:
                    break

                if not chunk:
                    break

                buf += chunk.decode(errors="ignore")

                while "\n" in buf:
                    ln, buf = buf.split("\n", 1)
                    ln = ln.strip("\r").strip()
                    if not ln:
                        continue

                    if not in_block:
                        if ln in start_markers or any(ln.startswith(m) for m in start_markers):
                            in_block = True
                            collected.append(ln)
                        else:
                            continue
                    else:
                        collected.append(ln)

            if not in_block:
                _LOGGER.debug("READ dataset %s -> empty (no start marker seen)", dataset_id)
                # ✅ viele RS232->LAN Gateways liefern den Block erst beim 2. Versuch
                if _retry:
                    await asyncio.sleep(0.25)
                    return await self._read_dataset_nolock(dataset_id, _retry=False)
                return []

            _LOGGER.debug("READ dataset %s -> %s", dataset_id, collected)

        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass

        # If stuck in 779-context: run ioBroker comm-fix then retry once
        if _retry and self._has_779(collected):
            _LOGGER.info(
                "READ dataset %s got 779-context (%s) -> running comm-fix 3401;0 + retry once",
                dataset_id,
                collected,
            )
            await self._comm_fix_3401_nolock()
            await asyncio.sleep(0.8)
            return await self._read_dataset_nolock(dataset_id, _retry=False)

        return collected

    # -------------------------------------------------------
    # WRITE helpers
    # -------------------------------------------------------

    async def _read_until_999_993_999(self, reader: asyncio.StreamReader) -> List[str]:
        lines: List[str] = []
        buffer = ""

        seen_start_999 = False
        seen_993_after_start = False

        try:
            while True:
                chunk = await asyncio.wait_for(reader.read(4096), timeout=self._write_timeout)
                if not chunk:
                    break

                buffer += chunk.decode(errors="ignore")

                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    line = line.strip("\r").strip()
                    if not line:
                        continue

                    lines.append(line)

                    if line == "999":
                        if not seen_start_999:
                            seen_start_999 = True
                            continue
                        if seen_start_999 and seen_993_after_start:
                            return lines

                    if line == "993" and seen_start_999:
                        seen_993_after_start = True

        except asyncio.TimeoutError:
            _LOGGER.warning(
                "Write response did not reach terminator within %.1fs; returning partial: %s",
                self._write_timeout,
                lines,
            )
            return lines

        return lines

    async def _write_lines_then_finalize(self, lines_to_send: List[str]) -> List[str]:
        """
        ioBroker-like:
        - send payload lines
        - send 999/993/999
        - read response (best effort)
        - DO NOT send 780 (ioBroker doesn't; your gateway ignores it)
        """
        reader, writer = await self._open()
        try:
            for ln in lines_to_send:
                writer.write((ln + "\r\n").encode("ascii"))
                await writer.drain()
                await asyncio.sleep(0.05)

            for fin in ("999", "993", "999"):
                writer.write((fin + "\r\n").encode("ascii"))
                await writer.drain()
                await asyncio.sleep(0.05)

            resp = await self._read_until_999_993_999(reader)
            return resp

        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass

    async def _write_command_with_payload(self, command_id: int, payload_line: str) -> List[str]:
        _LOGGER.debug("WRITE %s payload -> %s", command_id, payload_line)
        resp = await self._write_iobroker_command(command_id, [payload_line])
        _LOGGER.debug("WRITE %s result -> %s", command_id, resp)
        return resp

    async def _write_iobroker_command(self, command_id: int, payload_lines: List[str]) -> List[str]:
        """Write like ioBroker: command id, payload line(s), then 999."""
        reader, writer = await self._open()
        lines: List[str] = []
        raw = ""
        try:
            writer.write(f"{command_id}\r\n".encode("ascii"))
            await writer.drain()
            await asyncio.sleep(0.25)

            for line in payload_lines:
                writer.write((line + "\r\n").encode("ascii"))
                await writer.drain()
                await asyncio.sleep(0.25)

            writer.write(b"999\r\n")
            await writer.drain()

            deadline = asyncio.get_running_loop().time() + self._write_timeout
            sent_fix = False
            while asyncio.get_running_loop().time() < deadline:
                try:
                    chunk = await asyncio.wait_for(reader.read(4096), timeout=0.5)
                except asyncio.TimeoutError:
                    break
                if not chunk:
                    break

                raw += chunk.decode(errors="ignore")
                lines = [line.strip("\r") for line in raw.split("\n") if line.strip("\r").strip()]

                if "779" in raw and not sent_fix:
                    sent_fix = True
                    _LOGGER.warning("WRITE %s got 779; sending ioBroker comm-fix", command_id)
                    writer.write(f"{command_id}\r\n".encode("ascii"))
                    await writer.drain()
                    await asyncio.sleep(0.10)
                    writer.write(f"{command_id};0\r\n".encode("ascii"))
                    await writer.drain()
                    await asyncio.sleep(0.10)
                    writer.write(b"999\r\n")
                    await writer.drain()

                if "993\r\n999" in raw or raw.rstrip().endswith("999"):
                    break

            return lines
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass

    # -------------------------------------------------------
    # Parsers
    # -------------------------------------------------------

    def _parse_single_value(self, lines: List[str], prefix: str) -> Optional[int]:
        for ln in lines:
            if ln.startswith(prefix):
                parts = ln.split(";")
                if len(parts) >= 3:
                    return _to_int(parts[2])
        return None

    @staticmethod
    def _line_for_dataset(lines: List[str], dataset_id: int) -> Optional[str]:
        prefix = f"{dataset_id};"
        return next((line for line in lines if line.startswith(prefix)), None)

    @staticmethod
    def _split_complete_dataset(line: str, min_values: int = 0) -> List[str]:
        arr = line.split(";")
        if len(arr) < 2:
            raise ValueError(f"dataset too short: {line!r}")

        count = _to_int(arr[1])
        if count is None:
            raise ValueError(f"dataset has invalid count: {line!r}")

        expected_len = count + 2
        if len(arr) != expected_len:
            raise ValueError(
                f"dataset incomplete: got {len(arr)} fields, expected {expected_len}: {line!r}"
            )

        if count < min_values:
            raise ValueError(f"dataset has only {count} values, expected at least {min_values}")

        return arr

    def _parse_1800(self, lines: List[str]) -> dict:
        out: dict = {}
        for ln in lines:
            if not ln.startswith("1100;"):
                continue
            parts = ln.split(";")
            if len(parts) < 3:
                continue
            vals = parts[2:]
            if len(vals) >= 10:
                out["VL"] = _to_float10(vals[0])
                out["RL"] = _to_float10(vals[1])
                out["RLs"] = _to_float10(vals[2])
                out["HG"] = _to_float10(vals[3])
                out["AUT"] = _to_float10(vals[4])
                out["BWi"] = _to_float10(vals[5])
                out["BWs"] = _to_float10(vals[6])
                out["WQe"] = _to_float10(vals[7])
                out["WQa"] = _to_float10(vals[8])
                out["MK1VLi"] = _to_float10(vals[9])
        return out

    def _parse_3400(self, lines: List[str]) -> dict:
        for ln in lines:
            if not ln.startswith("3400;"):
                continue
            parts = ln.split(";")
            if len(parts) < 3:
                continue
            vals = parts[2:]
            res: dict = {}
            if len(vals) >= 4:
                res["AbwRLs"] = _to_float10(vals[0])
                res["EndpunktHK"] = _to_float10(vals[1])
                res["ParaVHK"] = _to_float10(vals[2])
                res["NachtAbs"] = _to_float10(vals[3])
            return res
        return {}

    # -------------------------------------------------------
    # High-level API
    # -------------------------------------------------------

    async def read_status(self) -> dict:
        data: dict = {}
        lines_1800 = await self.read_dataset(1800)
        data.update(self._parse_1800(lines_1800))

        lines_3405 = await self.read_dataset(3405)
        data["ModusHeizung"] = self._parse_single_value(lines_3405, "3405;")

        lines_3505 = await self.read_dataset(3505)
        data["ModusWW"] = self._parse_single_value(lines_3505, "3505;")

        lines_3501 = await self.read_dataset(3501)
        ww_soll_10 = self._parse_single_value(lines_3501, "3501;")
        if ww_soll_10 is not None:
            data["WW_SOLL"] = ww_soll_10 / 10.0

        lines_3400 = await self.read_dataset(3400)
        data.update(self._parse_3400(lines_3400))

        # ✅ Alias-Keys für HA-Sensoren (damit sie nicht "Unknown" sind)
        if "AUT" in data: data["aussentemperatur"] = data["AUT"]
        if "HG"  in data: data["heissgas"] = data["HG"]
        if "RL"  in data: data["rucklauf_ist"] = data["RL"]
        if "RLs" in data: data["rucklauf_soll"] = data["RLs"]
        if "VL"  in data: data["vorlauf"] = data["VL"]

        # Wärmequelle: e=Eintritt, a=Austritt (wie im ioBroker Adapter)
        if "WQa" in data: data["warmequelle_austritt"] = data["WQa"]
        if "WQe" in data: data["warmequelle_eintritt"] = data["WQe"]

        if "BWi" in data: data["warmwasser_ist"] = data["BWi"]

        # Warmwasser SOLL: nimm bevorzugt 3501 (WW_SOLL), sonst BWs
        if "WW_SOLL" in data:
            data["warmwasser_soll"] = data["WW_SOLL"]
        elif "BWs" in data:
            data["warmwasser_soll"] = data["BWs"]

        return data


    async def set_mode_ww(self, new_mode: int) -> List[str]:
        async with self._lock:
            lines_3505 = await self._read_dataset_nolock(3505, _retry=True)
            old_mode = self._parse_single_value(lines_3505, "3505;")
            if old_mode is None:
                old_mode = 0

            _LOGGER.debug("WRITE 3506 ioBroker-style old=%s new=%s", old_mode, new_mode)
            resp = await self._write_iobroker_command(3506, [f"3506;1;{new_mode}"])
            _LOGGER.debug("WRITE 3506 result -> %s", resp)
            return resp

    async def set_mode_heating(self, new_mode: int) -> list[str]:
        async with self._lock:
            lines_3405 = await self._read_dataset_nolock(3405, _retry=True)
            old_mode = self._parse_single_value(lines_3405, "3405;")
            if old_mode is None:
                old_mode = 0

            _LOGGER.debug("WRITE 3406 ioBroker-style old=%s new=%s", old_mode, new_mode)
            resp = await self._write_iobroker_command(3406, [f"3406;1;{new_mode}"])
            _LOGGER.debug("WRITE 3406 result -> %s", resp)
            return resp

    async def set_ww_target(self, value_c: float) -> list[str]:
        async with self._lock:
            v10 = int(round(value_c * 10))
            resp = await self._write_iobroker_command(3501, [f"3501;1;{v10}"])
            _LOGGER.debug("WRITE 3501 result -> %s", resp)
            return resp

    async def set_hyst_bw(self, value_c: float) -> list[str]:
        return await self._set_2100_value(9, value_c, "HystBW")

    async def set_hyst_hk(self, value_c: float) -> list[str]:
        return await self._set_2100_value(3, value_c, "HystHK")

    async def _set_2100_value(self, index: int, value_c: float, label: str) -> list[str]:
        v10 = int(round(value_c * 10))
        async with self._lock:
            lines_2100 = await self._read_dataset_nolock(2100, _retry=True)
            full = self._line_for_dataset(lines_2100, 2100)
            if not full:
                raise ValueError("2100 dataset missing full line")

            original = self._split_complete_dataset(full, min_values=16)
            if index >= len(original):
                raise ValueError(f"2100 dataset too short for {label} index {index}")

            arr = list(original)
            arr[0] = "2101"
            arr[index] = str(v10)

            changed = [i for i, (old, new) in enumerate(zip(original, arr)) if old != new]
            if changed != [0, index]:
                raise ValueError(f"refusing unsafe 2101 write; changed indexes: {changed}")

            payload = ";".join(arr)
            resp = await self._write_command_with_payload(2101, payload)
            _LOGGER.debug("WRITE 2101 (%s idx%s) result -> %s", label, index, resp)

            await asyncio.sleep(0.8)
            verify_lines = await self._read_dataset_nolock(2100, _retry=True)
            verify = self._line_for_dataset(verify_lines, 2100)
            if verify:
                verify_arr = self._split_complete_dataset(verify, min_values=16)
                if verify_arr[index] != str(v10):
                    raise ValueError(
                        f"{label} write not verified: expected {v10}, got {verify_arr[index]}"
                    )
            return resp

    async def set_heating_curve_value(self, index: int, value_c: float, label: str) -> list[str]:
        v10 = int(round(value_c * 10))
        async with self._lock:
            lines_3400 = await self._read_dataset_nolock(3400, _retry=True)
            full = self._line_for_dataset(lines_3400, 3400)
            if not full:
                raise ValueError("3400 dataset missing full line")

            original = self._split_complete_dataset(full, min_values=9)
            if index >= len(original):
                raise ValueError(f"3400 dataset too short for {label} index {index}")

            arr = list(original)
            arr[0] = "3401"
            arr[index] = str(v10)

            changed = [i for i, (old, new) in enumerate(zip(original, arr)) if old != new]
            if changed != [0, index]:
                raise ValueError(f"refusing unsafe 3401 write; changed indexes: {changed}")

            resp = await self._write_command_with_payload(3401, ";".join(arr))
            _LOGGER.debug("WRITE 3401 (%s idx%s) result -> %s", label, index, resp)
            return resp
