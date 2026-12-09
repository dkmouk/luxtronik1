# Luxtronik 1

<img src="assets/logo.svg" alt="Luxtronik 1 Logo" width="160">


Home Assistant custom integration for Luxtronik 1 heat pump controllers, developed for an Alpha Innotec LWC80 setup and based on the protocol behavior of the ioBroker `luxtronik1` adapter.

> Repository: <https://github.com/dkmouk/luxtronik1>

## Deutsch

### Was ist das?

Diese Integration bindet eine Luxtronik-1-Waermepumpensteuerung in Home Assistant ein. Sie liest Temperaturen, Statuswerte, Ein- und Ausgaenge, Betriebszeiten, Fehler-/Abschalttexte sowie Heizkurven- und Warmwasserwerte aus. Einige Werte koennen direkt aus Home Assistant gesetzt werden.

Die Integration ist fuer lokale TCP-Verbindungen zu Luxtronik-1-/RS232-LAN-Gateways gedacht.

### Funktionen

- Lokale Abfrage ueber TCP, ohne Cloud
- Konfiguration ueber den Home-Assistant-Dialog
- Sensoren fuer Temperaturen, Betriebszeiten, Status, Fehler und Abschaltungen
- Binary-Sensoren fuer Ein- und Ausgaenge
- Steuerung fuer Warmwasser-Solltemperatur
- Steuerung fuer Betriebsart Heizung und Warmwasser
- Steuerung fuer Hysterese Heizung / Brauchwasser
- Steuerung fuer Heizkurve: Soll-Abweichung Ruecklauf, Endpunkt, Parallelverschiebung und Nachtabsenkung
- Robustere Schreiblogik nach ioBroker-Vorbild mit Schutz gegen unvollstaendige Datensaetze

### Installation ueber HACS

1. In Home Assistant HACS oeffnen.
2. Zu `Integrationen` wechseln.
3. Rechts oben `Benutzerdefinierte Repositorys` oeffnen.
4. Repository eintragen:

   ```text
   https://github.com/dkmouk/luxtronik1
   ```

5. Kategorie `Integration` auswaehlen.
6. Integration installieren.
7. Home Assistant neu starten.
8. Unter `Einstellungen > Geraete & Dienste > Integration hinzufuegen` nach `Luxtronik 1` suchen.

### Manuelle Installation

Kopiere den Ordner:

```text
custom_components/luxtronik1
```

in deinen Home-Assistant-Konfigurationsordner:

```text
config/custom_components/luxtronik1
```

Danach Home Assistant neu starten und die Integration ueber die Benutzeroberflaeche hinzufuegen.

### Konfiguration

Im Konfigurationsdialog werden benoetigt:

- `host`: IP-Adresse oder Hostname des Luxtronik-1-Gateways
- `port`: TCP-Port, haeufig `23`
- `scan_interval`: Aktualisierungsintervall in Sekunden

### Brand Assets

Das Repository enthaelt Brand-Dateien im Stil anderer Home-Assistant-Integrationen:

```text
brand/
  icon.png
  icon@2x.png
  dark_icon.png
  dark_icon@2x.png
  logo.png
  logo@2x.png
  dark_logo.png
  dark_logo@2x.png
```

### Hinweise

Diese Integration schreibt bei einigen Parametern komplette Luxtronik-Datensaetze zurueck. Deshalb werden Hysterese- und Heizkurven-Schreibvorgaenge nur ausgefuehrt, wenn der zuvor gelesene Datensatz vollstaendig und plausibel ist.

Bitte neue Schreibfunktionen zuerst vorsichtig testen und Werte danach am Regler bzw. in Home Assistant pruefen.

### Debugging

Zum Debuggen kann fuer die Integration Debug-Logging aktiviert werden:

```yaml
logger:
  default: info
  logs:
    custom_components.luxtronik1: debug
```

Interessante Logzeilen beginnen typischerweise mit:

```text
READ dataset 1800
READ dataset 2100
READ dataset 3400
WRITE 2101
WRITE 3401
```

## English

### What is this?

This is a Home Assistant custom integration for Luxtronik 1 heat pump controllers. It reads temperatures, status values, digital inputs and outputs, runtime counters, readable error/shutdown messages, heating curve values and domestic hot water values. Some values can be changed directly from Home Assistant.

The integration is intended for local TCP connections to Luxtronik 1 / RS232-to-LAN gateways.

### Features

- Local TCP polling, no cloud
- Home Assistant config flow
- Sensors for temperatures, runtime values, status, errors and shutdowns
- Binary sensors for inputs and outputs
- Control for domestic hot water target temperature
- Control for heating and hot water operating modes
- Control for heating and hot water hysteresis
- Control for heating curve values: return offset, endpoint, parallel shift and night setback
- More defensive write handling inspired by the ioBroker adapter

### Installation with HACS

1. Open HACS in Home Assistant.
2. Go to `Integrations`.
3. Open `Custom repositories`.
4. Add this repository:

   ```text
   https://github.com/dkmouk/luxtronik1
   ```

5. Select category `Integration`.
6. Install the integration.
7. Restart Home Assistant.
8. Go to `Settings > Devices & services > Add integration` and search for `Luxtronik 1`.

### Manual Installation

Copy this folder:

```text
custom_components/luxtronik1
```

to your Home Assistant configuration directory:

```text
config/custom_components/luxtronik1
```

Restart Home Assistant and add the integration through the UI.

### Configuration

The config flow asks for:

- `host`: IP address or hostname of the Luxtronik 1 gateway
- `port`: TCP port, often `23`
- `scan_interval`: polling interval in seconds

### Brand Assets

The repository includes brand files in a layout similar to other Home Assistant integrations:

```text
brand/
  icon.png
  icon@2x.png
  dark_icon.png
  dark_icon@2x.png
  logo.png
  logo@2x.png
  dark_logo.png
  dark_logo@2x.png
```

### Notes

Some Luxtronik parameters are written back as complete protocol datasets. For that reason, hysteresis and heating curve writes are only attempted after a complete and plausible source dataset has been read.

Please test write functions carefully and verify changed values on the controller and in Home Assistant.

### Debugging

Enable debug logging for this integration:

```yaml
logger:
  default: info
  logs:
    custom_components.luxtronik1: debug
```

Useful log lines typically start with:

```text
READ dataset 1800
READ dataset 2100
READ dataset 3400
WRITE 2101
WRITE 3401
```
