# Infoblox Fan Summary

Ein Dienst `Fan Summary` pro Infoblox-Appliance (IPAM) statt `Node service fan1` ... `fan6`
(Plugin `infoblox_node_services`, Section `infoblox_node_services`, keine zusaetzlichen SNMP-Abfragen).

- Anzahl Luefter, alle "working" oder Liste der Luefter mit Status (warning = WARN, failed = CRIT)
- Langsamster und schnellster Luefter (RPM aus der Beschreibung), Metriken `ib_fan_rpm_min/max`, `ib_fans_not_ok`
- Details je Luefter

Aktivierung ueber das Discovery-Regelset **Infoblox fan summary (one service per host)** (ohne Regel wird nichts
entdeckt). Schwellwerte ueber **Infoblox fan summary levels**: Anzahl nicht arbeitender Luefter und
Untergrenze fuer die langsamste Drehzahl. Die Einzeldienste bei Bedarf per Regel
`Disabled services` abschalten: `Node service fan\d+$`.

Installation (CMK 2.5): `mkp/infoblox_fan_summary-1.0.0.mkp` installieren, `omd restart automation-helper`,
Discovery, aktivieren.
