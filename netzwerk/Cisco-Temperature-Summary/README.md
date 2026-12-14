# Cisco Temperature Summary

Ein Dienst `Temperature Summary` pro Host statt vieler Einzel-Dienste `Temperature module-N ...`
(Cisco Nexus/NX-OS u. a.). Nutzt die vorhandene Section `cisco_temperature` (keine zusaetzlichen
SNMP-Abfragen) und fasst alle Temperatursensoren zusammen (ohne Transceiver/DOM-Sensoren):

- Hoechstwert mit Sensorname und Sensoranzahl, Metrik `temp` (Maximum)
- Status = schlechtester Sensor nach den vom Geraet gemeldeten Schwellen
- Details: Maximum je Gruppe (CPU, VRM, TD2, INLET, OUTLET, Fex)

Aktivierung pro Host ueber das Discovery-Regelset **Cisco temperature summary (one service per host)**
(ohne Regel wird nichts entdeckt). Die Einzeldienste bei Bedarf per Regel `Disabled services`
abschalten: `Temperature (module|Fex)-`.

Installation (CMK 2.5): `mkp/cisco_temperature_summary-1.1.0.mkp` per `mkp add/enable` oder in der GUI;
danach `omd restart automation-helper` (lokale agent_based-Plugins), Discovery, aktivieren.

Version 1.1.0: zusaetzlich Check-Regelsatz fuer Schwellwerte (Temperature: obere Grenzen fuer die Maximaltemperatur, optional Geraetegrenzen ignorieren; Fan: Grenzen fuer die Anzahl ausgefallener Luefter).
