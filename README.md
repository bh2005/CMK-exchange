# CMK-exchange

Erweiterungen für [Checkmk](https://checkmk.com/): Special Agents, Dashlets, Snapins und Hilfswerkzeuge.
Vieles davon ist für die [Checkmk Exchange](https://exchange.checkmk.com/) gedacht, manches ist ein Werkzeug,
das im Alltag gewachsen ist und hier einfach zum Mitnehmen liegt.

![License](https://img.shields.io/badge/license-GPLv2-blue)
![Checkmk](https://img.shields.io/badge/Checkmk-2.4%20%7C%202.5-green)

> **Stand:** Neue Arbeit zielt auf **Checkmk 2.5** (Ordner `cmk25/`). Ältere Pakete für 2.3/2.4 bleiben erhalten.
> Getestet wird zuletzt mit Checkmk 2.5.0p18 (Pro).

---

## Inhalt auf einen Blick

### Netzwerk

| Erweiterung | Was sie tut | Typ | Checkmk |
| --- | --- | --- | --- |
| [**ExtremeCloud-XIQ**](netzwerk/ExtremeCloud-XIQ/) | Access Points, Radios, SSIDs und LLDP-Nachbarn aus Extreme CloudIQ; legt AP-Hosts per Piggyback an | Special Agent (MKP) | 2.4 / 2.5 |
| [**Topologie-Export (draw.io)**](netzwerk/NVDCT-Topologie-drawio/) | Lädt die LLDP-Topologie aus dem NVDCT als draw.io-Datei herunter: ganzer Standort oder Host plus Ebenen, große Standorte auf mehrere Seiten verteilt | GUI-Seite (MKP) | 2.5 |
| [**LibreSpeed Speedtest**](netzwerk/Librespeed/) | Misst per Agent-Plugin Download, Upload und Latenz zu einem eigenen LibreSpeed-Server | Agent-Plugin + Check (MKP) | 2.5 |
| [**Cisco Fan Summary**](netzwerk/Cisco-Fan-Summary/) | Ein Lüfter-Dienst je Cisco-Gerät (Nexus-Fantrays und klassische ENVMON-Tabelle) statt vieler Einzeldienste | Check-Plugin (MKP) | 2.5 |
| [**Cisco Temperature Summary**](netzwerk/Cisco-Temperature-Summary/) | Ein Temperatur-Dienst je Cisco-Gerät: Höchstwert, Status des schlechtesten Sensors | Check-Plugin (MKP) | 2.5 |
| [**Extreme VSP Summary**](netzwerk/Extreme-VSP-Summary/) | Je ein Temperatur- und Lüfter-Dienst pro VSP-Switch | Check-Plugin (MKP) | 2.5 |
| [**Infoblox Fan Summary**](netzwerk/Infoblox-Fan-Summary/) | Ein Lüfter-Dienst je Infoblox-Appliance mit kleinster und größter Drehzahl | Check-Plugin (MKP) | 2.5 |
| [**SMSEagle Gateway**](netzwerk/SMSEagle-Gateway/) | Überwacht SMSEagle-SMS-Gateways über SNMP: Modem, SIM, Netzanmeldung, Signalstärke, Postausgang, Sendefehler, Sensoren | Check-Plugin (MKP) | 2.5 |

### Sicherheit

| Erweiterung | Was sie tut | Typ | Checkmk |
| --- | --- | --- | --- |
| [**CVE-Scanner**](sicherheit/cve-scanner/) | Prüft Paketlisten aus dem HW/SW-Inventory auf bekannte Schwachstellen (OSV, KEV, CVSS) und meldet das als Services | Skript + Check-Plugin | 2.5 |
| [**Login Check**](sicherheit/logincheck/) | Prüft einen Web-Login per HTTP POST | Special Agent (MKP) | 2.4 / 2.5 |

### Dashboards und Visualisierung

| Erweiterung | Was sie tut | Typ | Checkmk |
| --- | --- | --- | --- |
| [**Zeitraum-Regler**](dashboards/TimeRangeSelector/) | Knopfleiste, die alle Graphen eines Dashboards gleichzeitig auf 4 h / 24 h / 3 d / 7 d / 30 d setzt | Dashlet (HTML) | 2.5 |
| [**Zeitraum-Regler mit Sprungliste**](dashboards/TimeRangeSelectorJumpList/) | Wie oben, zusätzlich Dropdown zum Springen zu Dashboard-Abschnitten | Dashlet (HTML) | 2.5 |
| [**Universal-Link**](dashboards/UniversalLink/) | Kachel oder Button, der auf ein Dashboard, eine View oder eine URL verweist | Dashlet (IFrame) | 2.5 |
| [**OrbVis-Board-Generator**](dashboards/orbvis-board-generator/) | Erzeugt aus einer Hostgruppe oder einem Label ein [OrbVis](https://github.com/makanakoeln/orbvis)-Board als Startpunkt, inkl. AutoMap aus CDP/LLDP | Hilfsskript | 2.5 |

### Betrieb und Facility

| Erweiterung | Was sie tut | Typ | Checkmk |
| --- | --- | --- | --- |
| [**Ticket-System**](betrieb/ticket-system/) | Seitenleiste mit einfachem Ticketsystem, optional automatisches Schließen bei Recovery | Snapin | 2.4 / 2.5 |
| [**Tank-Spion LX-NET**](betrieb/LX-NET-Tankspion/) | Füllstand von TECSON Tank-Spion LX-NET / LX-Q-NET über deren Weboberfläche | Special Agent (MKP) | 2.4 |
| [**Downtime für abgeschaltete Geräte**](betrieb/Host-Off-Downtime/) | Hosts, die per Hostname, Label oder Tag als abschaltbar gelten, bekommen nach einer Mindestzeit DOWN eine Downtime (auch für ihre Dienste), die beim Wiedereinschalten verschwindet | Active Check (MKP) | 2.5 |
| [**Service Group States**](betrieb/Servicegroup-States/) | Ein Dienst je Service-Gruppe, Alarm bei einem, n, x % oder allen Mitgliedern mit Problem oder stale; korrigierte Fassung des Pakets von Kuhn & Rueß | Special Agent (MKP) | 2.4 / 2.5 |

### Benachrichtigungen

| Erweiterung | Was sie tut | Typ | Checkmk |
| --- | --- | --- | --- |
| [**SMSEagle API v2**](notification/SMSEagle-API-v2/) | SMS, TTS- oder WAV-Anruf über SMSEagle-Gateways, Empfänger aus Nummern, Kontakten und Gruppen, Ausweichgerät, Wiederholung bei Störungen | Notification (MKP) | 2.5 |

---

## Highlights

### ExtremeCloud-XIQ

Special Agent für **Extreme Networks CloudIQ**, getestet in Umgebungen mit mehr als 1000 Access Points.

* **Zero-Touch:** AP-Hosts entstehen automatisch per Piggyback und Dynamic Host Management.
* **Host-Attribute:** IPv4-Adresse, Alias und Standort kommen aus der Cloud.
* **Tiefe Einblicke:** Radio-Bänder (2,4 / 5 / 6 GHz), SSIDs, LLDP-Nachbarn.
* **API-schonend:** JWT-Caching, Paging und Behandlung von Rate-Limits.

Aktuelles Paket: `netzwerk/ExtremeCloud-XIQ/mkp/xiq_cloud_agent-0.4.5.mkp`.
Details in der [Anleitung zum XIQ-Agent](netzwerk/ExtremeCloud-XIQ/README.md).

### LibreSpeed Speedtest

Misst alle 5 Minuten die reale Geschwindigkeit eines Standorts zu einem eigenen
[LibreSpeed](https://github.com/librespeed/speedtest)-Server.

* Download, Upload, Latenz, Jitter und Verlust in einem Service, mit Graphen
* Schwellen per Regel in der GUI
* Agent-Plugin in reinem Python, kein zusätzliches Binary auf den Standort-Servern
* Zeit und Datenmenge je Messung sind begrenzt

Aktuelles Paket: `netzwerk/Librespeed/mkp/librespeed_speedtest-1.0.0.mkp`.
Details in der [Anleitung zum LibreSpeed-Plugin](netzwerk/Librespeed/README.md).

### CVE-Scanner

Läuft direkt auf dem Checkmk-Server und liest die Inventory-Daten aus dem Dateisystem. Es braucht weder HTTP-Aufrufe
noch einen API-User, und es funktioniert mit mehreren Sites.

* Ergebnis als Services: **CVE Scan** je Host und **CVE Scanner Run** für den Lauf selbst
* Schwellen für KEV, Critical und High sowie für das Alter des Scans
* Unvollständige Prüfungen (API-Ausfall) werden als UNKNOWN gemeldet statt als OK
* Distro-Revision wird mitgeprüft, das reduziert Fehlalarme

Siehe [README](sicherheit/cve-scanner/README.md), [INSTALL](sicherheit/cve-scanner/INSTALL.md), [USAGE](sicherheit/cve-scanner/USAGE.md)
und [Check-Beschreibung](sicherheit/cve-scanner/cmk25/CHECKMK_CHECK.md).

### Dashboard-Werkzeuge

Der **Zeitraum-Regler** löst ein Problem, das Checkmk selbst nicht löst: Ein Dashboard mit vielen Graphen lässt sich
nicht mit einem Klick auf einen anderen Zeitraum stellen. Der Regler ist ein einzelnes HTML-Widget ohne Abhängigkeiten.
Der **Universal-Link** ersetzt die in 2.5 entfernte klassische Dashlet-API durch die `IFrameDashlet`-Schnittstelle.

---

## Hilfsskripte

Kleine Werkzeuge unter [tools/](tools/). Sie sind nicht als Paket gedacht, sondern zum Anpassen.

| Skript | Zweck |
| --- | --- |
| [create_plugin_structure.sh](tools/bash/create_plugin_structure.sh) | Legt die Ordnerstruktur für eine neue Erweiterung an |
| [special_agent_skeleton.sh](tools/bash/special_agent_skeleton.sh) | Erzeugt das Gerüst eines Special Agents für 2.5, mit Vorlage für die Anmeldung |
| [checkman_from_checks.sh](tools/bash/checkman_from_checks.sh) | Erzeugt Checkman-Seiten aus vorhandenen Checks |
| [dev_restart_adv.sh](tools/bash/dev_restart_adv.sh) | Startet beim Entwickeln gezielt Dienste neu und leert den Python-Cache |
| [debug_registration_snapin.py](tools/python/debug_registration_snapin.py) | Zeigt, warum ein Snapin nicht geladen wird |
| [debug_sophosxg_s2s.py](tools/python/debug_sophosxg_s2s.py) | Prüft, ob ein Check geladen und registriert ist (Beispiel: `sophosxg_s2s`) |
| [inv_hosts_from_folder.py](tools/python/inv_hosts_from_folder.py) | Liest das HW/SW-Inventory aller Hosts eines Ordners (2.4) |
| [xiq_create_hosts_from_inventory.py](tools/python/xiq_create_hosts_from_inventory.py) | Legt Switches oder APs aus dem XIQ-Inventory als Hosts an |
| [password_store_read.py](tools/python/password_store_read.py) | Liest einen Eintrag aus dem Passwortspeicher |
| [list_redis_db0_contents.py](tools/python/list_redis_db0_contents.py) | Listet den Inhalt einer Redis-Datenbank |
| [dir_tree_to_md.py](tools/python/dir_tree_to_md.py) | Gibt einen Verzeichnisbaum als Text für die Doku aus |

---

## Struktur

```text
CMK-exchange/
├── netzwerk/       ExtremeCloud-XIQ, LibreSpeed Speedtest, Summary-Checks für Cisco, Extreme VSP, Infoblox, SMSEagle Gateway
├── sicherheit/     CVE-Scanner, Login Check
├── dashboards/     Zeitraum-Regler, Universal-Link, OrbVis-Board-Generator
├── betrieb/        Ticket-System, Tank-Spion LX-NET, Downtime für abgeschaltete Geräte, Service Group States
├── notification/   SMSEagle API v2
├── tools/          Entwicklungs- und Betriebshilfen (bash, python)
├── docs/           Leitfäden (guidelines/) und Entwicklungsumgebung (dev-env.md)
└── archiv/         Ältere Archive und Entwürfe
```

Fast jede Erweiterung hat einen Ordner `cmk25/` für Checkmk 2.5. Dort liegt der aktuelle Stand.

---

## Installation

### Als MKP

Über die GUI: **Setup > Extensions > Extension Packages > Upload package**.

Oder per CLI als Site-User:

```bash
mkp add /pfad/zum/paket.mkp
mkp enable <name> <version>
mkp list
```

Bei Checkmk 2.2 und älter heißt der Befehl `mkp install`.

### Als Dateien (Dashlets, Snapins, `cmk25/`)

Die Dateien aus `cmk25/` gehören in die Site, jeweils unter `~/local/`. Welche Pfade gelten, steht in der README der
jeweiligen Erweiterung. Danach braucht es meist einen Neustart der Dienste:

```bash
omd restart apache
omd restart automation-helper   # nach neuen agent_based-Plugins
```

> **Hinweis zu Checkmk 2.5:** Nach neuen Plugins unter `agent_based/` muss der `automation-helper` neu gestartet
> werden, sonst meldet Checkmk „Unimplemented check“. Außerdem hilft `cmk -O`.

---

## Tipps

### Piggyback-Hosts aktiv prüfen

Viele Agents hier liefern Piggyback-Daten (zum Beispiel XIQ). Ein Piggyback-Host hat von sich aus keinen eigenen
Erreichbarkeitstest. Wenn der Agent die IPv4-Adresse setzt, richte als **Host Check Command** einen
**Smart PING** oder **ICMP Echo Request** ein.

### Passwörter

Zugangsdaten gehören in den **Passwortspeicher** (*Setup > General > Passwords*) und nicht in die Regel. In einer
Regel stehen sie sonst im Klartext auf der Kommandozeile des Agents.

---

## Mitwirken

* **Fehler und Wünsche:** bitte als [Issue](https://github.com/bh2005/CMK-exchange/issues) melden. Hilfreich sind Checkmk-Version,
  Edition und der Auszug aus `~/var/log/` oder die Ausgabe von `cmk -d <host>`.
* **Pull Requests** sind willkommen. Neue Plugins sollen die API-Struktur von Checkmk 2.4 oder 2.5 nutzen (`cmk.agent_based.v2`,
  `cmk.rulesets.v1`, `cmk.server_side_calls.v1`). Die Leitfäden unter [docs/guidelines/](docs/guidelines/) beschreiben die Konventionen.

### Leitfäden

| Thema | Datei |
| --- | --- |
| Special Agents | [guideline_special.md](docs/guidelines/guideline_special.md) |
| SNMP-Checks | [guideline_snmp_check.md](docs/guidelines/guideline_snmp_check.md) |
| Dashlets | [guideline_dashlets.md](docs/guidelines/guideline_dashlets.md) |
| Snapins | [guideline_snapin.md](docs/guidelines/guideline_snapin.md) |
| Benachrichtigungen | [guideline_notifications.md](docs/guidelines/guideline_notifications.md) |
| Spool-Dateien | [guideline_spool.md](docs/guidelines/guideline_spool.md) |

### Betriebsanleitungen

Diese beiden Dokumente sind keine Entwicklungsleitfäden, sondern Anleitungen für den Betrieb:

| Thema | Datei |
| --- | --- |
| Synthetic Monitoring mit Robotmk | [guideline_robotmk.md](docs/guidelines/guideline_robotmk.md) |
| rsyslog-Server unter Debian 13 | [guideline_rsyslog_deb.md](docs/guidelines/guideline_rsyslog_deb.md) |

---

## Lizenz

Alle Erweiterungen stehen unter der **GNU General Public License v2 (GPLv2)**, siehe [LICENSE](LICENSE).

---

**Autor:** [Bernd Holzhauer](https://github.com/bh2005)
