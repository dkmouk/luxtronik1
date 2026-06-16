DOMAIN = "luxtronik1"

CONF_HOST = "host"
CONF_PORT = "port"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_PORT = 23
DEFAULT_SCAN_INTERVAL = 30  # Sekunden

# Keys im Daten-Dict (wie "States" in ioBroker – nur als Beispiel)
KEY_OUTDOOR_TEMP = "outdoor_temp"
KEY_WW_ACTUAL = "ww_actual"
KEY_WW_TARGET = "ww_target"
KEY_FLOW_ACTUAL = "flow_actual"
KEY_RETURN_ACTUAL = "return_actual"

KEY_MODE_HEATING = "mode_heating"
KEY_MODE_WW = "mode_ww"

# custom_components/luxtronik1/const.py
PARTY_TIMEOUT_SECONDS = 2 * 60 * 60  # 2 Stunden

MODE_MAP = {"AUTO": 0, "PARTY": 2, "FERIEN": 3, "AUS": 4}
MODE_MAP_REV = {v: k for k, v in MODE_MAP.items()}
