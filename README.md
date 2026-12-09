Luxtronik 1

<img src="assets/logo.svg" alt="Luxtronik 1 Logo" width="160">

Home Assistant custom integration for Luxtronik 1 heat pump controllers, developed for an Alpha Innotec LWC80 setup and based on the protocol behavior of the ioBroker luxtronik1 adapter.

Repository: https://github.com/dkmouk/luxtronik1

Deutsch

Was ist das?

Diese Integration bindet eine Luxtronik-1-Waermepumpensteuerung in Home Assistant ein. Sie liest Temperaturen, Statuswerte, Ein- und Ausgaenge, Betriebszeiten, Fehler-/Abschalttexte sowie Heizkurven- und Warmwasserwerte aus. Einige Werte koennen direkt aus Home Assistant gesetzt werden.

Die Integration ist fuer lokale TCP-Verbindungen zu Luxtronik-1-/RS232-LAN-Gateways gedacht.

Funktionen

Lokale Abfrage ueber TCP, ohne Cloud

Konfiguration ueber den Home-Assistant-Dialog

Sensoren fuer Temperaturen, Betriebszeiten, Status, Fehler und Abschaltungen

Binary-Sensoren fuer Ein- und Ausgaenge

Steuerung fuer Warmwasser-Solltemperatur

Steuerung fuer Betriebsart Heizung und Warmwasser

Steuerung fuer Hysterese Heizung / Brauchwasser

Steuerung fuer Heizkurve: Soll-Abweichung Ruecklauf, Endpunkt, Parallelverschiebung und Nachtabsenkung

Robustere Schreiblogik nach ioBroker-Vorbild mit Schutz gegen unvollstaendige Datensaetze

Warmwasser-Sollwert und Issue #1

Für Version 0.1.0 wurde gemeldet, dass der Warmwasser-Sollwert nach einer Änderung über Home Assistant am Reglerdisplay auf 0 °C stand und die Warmwasserbereitung ausblieb. Der Regler antwortete mit 779;3501;1. Ob der unten beschriebene Patch den Nullwert auf der betroffenen Anlage verhindert, ist offen. Fehlerbericht #1

Mit dem separaten Patch für 0.1.0 bleibt der Sollwert für Automationen schreibbar. Beim regelmäßigen Lesen verwendet die Integration den Sollwert aus den Betriebsdaten (1800, Feld BWs). Eine Leseabfrage löst keinen Heizkurvenbefehl 3401;0 mehr aus. Beim Setzen sendet die Integration den gewünschten Sollwert einmal und prüft ihn anschließend durch separate Statusabfragen. Bis die Betriebsdaten den neuen Wert zeigen, können einige Sekunden vergehen.

Bei „unbestätigt“ oder 779 zuerst den Warmwasser-Sollwert am Reglerdisplay ablesen, bevor du den Auftrag wiederholst. Eine Änderung kann bereits übernommen worden sein. Zeigt das Display 0 °C, stelle den üblichen Sollwert am Regler wieder ein. Für einen Fehlerbericht helfen Uhrzeit, gewünschter Sollwert, angezeigter Sollwert, installierte Version bzw. Patchstand und ein Debug-Log von etwa einer Minute vor bis zwei Minuten nach dem Vorgang.

Patch manuell einspielen: Wenn du das Patch-Paket für 0.1.0 verwendest, sichere zuerst protocol.py, coordinator.py und number.py aus config/custom_components/luxtronik1/. Ersetze die drei Dateien gemeinsam durch die gleichnamigen Dateien aus dem Paket und starte Home Assistant neu. Zum Zurücksetzen kopiere die drei gesicherten Dateien zurück und starte Home Assistant erneut.

Installation ueber HACS

In Home Assistant HACS oeffnen.

Zu Integrationen wechseln.

Rechts oben Benutzerdefinierte Repositorys oeffnen.

Repository eintragen:

https://github.com/dkmouk/luxtronik1

Kategorie Integration auswaehlen.

Integration installieren.

Home Assistant neu starten.

Unter Einstellungen > Geraete & Dienste > Integration hinzufuegen nach Luxtronik 1 suchen.

Manuelle Installation

Kopiere den Ordner:

custom_components/luxtronik1

in deinen Home-Assistant-Konfigurationsordner:

config/custom_components/luxtronik1

Danach Home Assistant neu starten und die Integration ueber die Benutzeroberflaeche hinzufuegen.

Konfiguration

Im Konfigurationsdialog werden benoetigt:

host: IP-Adresse oder Hostname des Luxtronik-1-Gateways

port: TCP-Port, haeufig 23

scan_interval: Aktualisierungsintervall in Sekunden

Brand Assets

Das Repository enthaelt Brand-Dateien im Stil anderer Home-Assistant-Integrationen:

brand/
  icon.png
  icon@2x.png
  dark_icon.png
  dark_icon@2x.png
  logo.png
  logo@2x.png
  dark_logo.png
  dark_logo@2x.png

Hinweise

Diese Integration schreibt bei einigen Parametern komplette Luxtronik-Datensaetze zurueck. Deshalb werden Hysterese- und Heizkurven-Schreibvorgaenge nur ausgefuehrt, wenn der zuvor gelesene Datensatz vollstaendig und plausibel ist.

Bitte neue Schreibfunktionen zuerst vorsichtig testen und Werte danach am Regler bzw. in Home Assistant pruefen.

Debugging

Zum Debuggen kann fuer die Integration Debug-Logging aktiviert werden:

logger:
  default: info
  logs:
    custom_components.luxtronik1: debug

Interessante Logzeilen beginnen typischerweise mit:

READ dataset 1800
READ dataset 2100
READ dataset 3400
WRITE 2101
WRITE 3401

English

What is this?

This is a Home Assistant custom integration for Luxtronik 1 heat pump controllers. It reads temperatures, status values, digital inputs and outputs, runtime counters, readable error/shutdown messages, heating curve values and domestic hot water values. Some values can be changed directly from Home Assistant.

The integration is intended for local TCP connections to Luxtronik 1 / RS232-to-LAN gateways.

Features

Local TCP polling, no cloud

Home Assistant config flow

Sensors for temperatures, runtime values, status, errors and shutdowns

Binary sensors for inputs and outputs

Control for domestic hot water target temperature

Control for heating and hot water operating modes

Control for heating and hot water hysteresis

Control for heating curve values: return offset, endpoint, parallel shift and night setback

More defensive write handling inspired by the ioBroker adapter

Hot-water setpoint and issue #1

A user running version 0.1.0 reported that changing the hot-water setpoint in Home Assistant left 0 °C on the controller display and stopped water heating. The controller returned 779;3501;1. Whether the patch below prevents the zero setpoint on the affected unit remains open. Issue #1

With the separate patch for 0.1.0, automations can still set the hot-water target. Routine polling reads the target from operating data (dataset 1800, field BWs). Reads no longer trigger the heating-curve command 3401;0. Each setpoint request sends the requested value once, then checks it through separate status reads. Operating data can take several seconds to reflect a change.

If Home Assistant reports an unconfirmed write or 779, check the hot-water setpoint on the controller display before repeating the request. The controller may already have applied it. If the display shows a target of 0 °C, restore your usual setpoint at the controller. When reporting the issue, include the time, requested and displayed setpoints, installed version and patch status, and a debug log covering about one minute before to two minutes after the request.

Applying the patch manually: If you have the patch package for 0.1.0, back up protocol.py, coordinator.py and number.py in config/custom_components/luxtronik1/. Replace all three with the corresponding files from the package and restart Home Assistant. To roll back, restore the three backups and restart Home Assistant.

Installation with HACS

Open HACS in Home Assistant.

Go to Integrations.

Open Custom repositories.

Add this repository:

https://github.com/dkmouk/luxtronik1

Select category Integration.

Install the integration.

Restart Home Assistant.

Go to Settings > Devices & services > Add integration and search for Luxtronik 1.

Manual Installation

Copy this folder:

custom_components/luxtronik1

to your Home Assistant configuration directory:

config/custom_components/luxtronik1

Restart Home Assistant and add the integration through the UI.

Configuration

The config flow asks for:

host: IP address or hostname of the Luxtronik 1 gateway

port: TCP port, often 23

scan_interval: polling interval in seconds

Brand Assets

The repository includes brand files in a layout similar to other Home Assistant integrations:

brand/
  icon.png
  icon@2x.png
  dark_icon.png
  dark_icon@2x.png
  logo.png
  logo@2x.png
  dark_logo.png
  dark_logo@2x.png

Notes

Some Luxtronik parameters are written back as complete protocol datasets. For that reason, hysteresis and heating curve writes are only attempted after a complete and plausible source dataset has been read.

Please test write functions carefully and verify changed values on the controller and in Home Assistant.

Debugging

Enable debug logging for this integration:

logger:
  default: info
  logs:
    custom_components.luxtronik1: debug

Useful log lines typically start with:

READ dataset 1800
READ dataset 2100
READ dataset 3400
WRITE 2101
WRITE 3401
