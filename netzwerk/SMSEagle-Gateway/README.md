# SMSEagle Gateway (SNMP-Checks)

Überwacht [SMSEagle](https://www.smseagle.eu/)-Hardware-SMS-Gateways in Checkmk 2.5 über SNMP.
Es braucht weder Agent noch API-Token: Die Werte liefert das Gerät als NET-SNMP-Extend-Einträge.

## Services

| Service | Inhalt | Standardschwellen |
| --- | --- | --- |
| `SMS Modem <n>` | SIM-Status, Netzanmeldung, Netzname, Signalstärke | Signal WARN unter 30 %, CRIT unter 15 %. CRIT bei deaktiviertem Modem, SIM nicht bereit, nicht angemeldet, kein Signal |
| `SMS Sending` | Nachrichten im Postausgang, Sendefehler und gesendete SMS der letzten 24 h, gesendet im letzten Monat, Posteingang | Postausgang 5 / 20, Sendefehler 1 / 10 |
| `Sensor Temperature`, `Sensor Humidity` | nur wenn ein Sensor angeschlossen ist | keine |

Die Schwellen sind über die Regeln *SMSEagle modem* und *SMSEagle SMS sending* einstellbar.

Gefunden werden nur Modems, die bei der Service-Erkennung **aktiviert** sind. Wird ein gefundenes Modem
später deaktiviert, geht der Service auf CRIT. Ein leerer Steckplatz erzeugt so keinen Alarm.

Alte Firmware (6.0x) liefert keinen SIM- und Anmeldestatus; dort werden Netzname und Signal geprüft.

## Voraussetzungen

1. Am SMSEagle SNMP aktivieren (*Settings > Network > SNMP*) und den Checkmk-Server zulassen.
2. In Checkmk den Host als SNMP-Host anlegen (SNMP v2c oder v3).

## Installation

```bash
mkp add smseagle_gw-1.0.0.mkp
mkp enable smseagle_gw 1.0.0
omd restart apache
omd restart automation-helper
cmk -II <host> && cmk -O
```
