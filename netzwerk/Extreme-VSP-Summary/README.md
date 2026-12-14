# Extreme VSP Summary

Extreme VSP / Fabric Engine: ein Dienst **Temperature Summary** und ein Dienst **Fan Summary** pro Switch
statt je eines Dienstes pro Sensor (`VSP Switch <Sensor> Temperature`, `VSP Switch Fan <Fan>`).

- Basiert auf den vorhandenen Sections `extreme_vsp_switches_temperature` / `extreme_vsp_switches_fan` (kein zusaetzlicher SNMP-Traffic).
- Discovery-Regeln: `Extreme VSP temperature summary`, `Extreme VSP fan summary` (Dienste nur dort, wo aktiviert).
- Check-Regeln: Temperatur (Standard 50/60 °C auf den hoechsten Wert); Luefter (Anzahl nicht laufender Luefter, Mindest-RPM).
- Graphs: Luefter-Drehzahl (langsamster/schnellster), Luefter nicht up.
- Einzeldienste per Regel "Disabled services" deaktivieren: `VSP Switch .* Temperature$`, `VSP Switch Fan `.

Installation: `mkp add mkp/extreme_vsp_summary-1.0.0.mkp && mkp enable extreme_vsp_summary 1.0.0`, dann `omd restart automation-helper`, `cmk -O`.
