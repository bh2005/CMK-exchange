# Cisco Fan Summary

Ein Dienst `Fan Summary` pro Host statt vieler Einzel-Dienste `Fan PowerSupply-N Fan-N` /
`Fan Fan Module-N` (Plugin `cisco_fantray`). Nutzt die vorhandene Section `cisco_fantray`
(keine zusaetzlichen SNMP-Abfragen):

- Summary: Anzahl Luefter, alle OK oder Liste der nicht-OK Luefter mit Zustandstext
- Status = schlechtester Einzelstatus (powered down / partial failure = CRIT, unknown = UNKNOWN)
- Metriken `fans_ok`, `fans_not_ok`; Details je Luefter

Aktivierung ueber das Discovery-Regelset **Cisco fan summary (one service per host)** (ohne Regel
wird nichts entdeckt). Die Einzeldienste bei Bedarf per Regel `Disabled services` abschalten:
`Fan (PowerSupply-|Fan Module-)`.

Installation (CMK 2.5): `mkp/cisco_fantray_summary-1.2.0.mkp` installieren, `omd restart automation-helper`,
Discovery, aktivieren.

Version 1.1.0: zusaetzlich Check-Regelsatz (Grenzen fuer die Anzahl nicht-OK Luefter, statt Einzelstatus) und Graph `Fans` (Metriken fans_ok/fans_not_ok).

Version 1.2.0: zusaetzlich `cisco_fan_summary` fuer die klassische CISCO-ENVMON-Tabelle (Plugin `cisco_fan`, Dienste `FAN Switch 1 - FAN - T1 1`, `FAN Chassis Fan Tray N` ...). Discovery-Regelset "Cisco fan summary, ENVMON (one service per host)", Check-Regelset "Cisco fan summary levels, ENVMON". Einzeldienste bei Bedarf per `Disabled services` abschalten: `FAN (?!Summary$)`.
