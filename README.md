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

| Erweiterung | Was sie tut | Typ | Checkmk |
| --- | --- | --- | --- |
| [**ExtremeCloud-XIQ**](special_agents/ExtremeCloud-XIQ/) | Access Points, Radios, SSIDs und LLDP-Nachbarn aus Extreme CloudIQ; legt AP-Hosts per Piggyback an | Special Agent (MKP) | 2.4 / 2.5 |
| [**CVE-Scanner**](cmk_cve_scanner/) | Prüft Paketlisten aus dem HW/SW-Inventory auf bekannte Schwachstellen (OSV, KEV, CVSS) und meldet das als Services | Skript + Check-Plugin | 2.5 |
| [**Zeitraum-Regler**](dashlets/TimeRangeSelector/) | Knopfleiste, die alle Graphen eines Dashboards gleichzeitig auf 4 h / 24 h / 3 d / 7 d / 30 d setzt | Dashlet (HTML) | 2.5 |
| [**Zeitraum-Regler mit Sprungliste**](dashlets/TimeRangeSelectorJumpList/) | Wie oben, zusätzlich Dropdown zum Springen zu Dashboard-Abschnitten | Dashlet (HTML) | 2.5 |
| [**Universal-Link**](dashlets/UniversalLink/) | Kachel oder Button, der auf ein Dashboard, eine View oder eine URL verweist | Dashlet (IFrame) | 2.5 |
| [**OrbVis-Board-Generator**](helper_scripts/orbvis_board_generator/) | Erzeugt aus einer Hostgruppe oder einem Label ein [OrbVis](https://github.com/makanakoeln/orbvis)-Board als Startpunkt, inkl. AutoMap aus CDP/LLDP | Hilfsskript | 2.5 |
| [**Ticket-System**](snapins/cmk-ticket-system/) | Seitenleiste mit einfachem Ticketsystem, optional automatisches Schließen bei Recovery | Snapin | 2.4 / 2.5 |
| [**Tank-Spion LX-NET**](special_agents/LX-NET-Tankspion/) | Füllstand von TECSON Tank-Spion LX-NET / LX-Q-NET über deren Weboberfläche | Special Agent (MKP) | 2.4 |
| [**Login Check**](special_agents/logincheck/) | Prüft einen Web-Login per HTTP POST | Special Agent (MKP) | 2.4 / 2.5 |

---

## Highlights

### ExtremeCloud-XIQ

Special Agent für **Extreme Networks CloudIQ**, getestet in Umgebungen mit mehr als 1000 Access Points.

* **Zero-Touch:** AP-Hosts entstehen automatisch per Piggyback und Dynamic Host Management.
* **Host-Attribute:** IPv4-Adresse, Alias und Standort kommen aus der Cloud.
* **Tiefe Einblicke:** Radio-Bänder (2,4 / 5 / 6 GHz), SSIDs, LLDP-Nachbarn.
* **API-schonend:** JWT-Caching, Paging und Behandlung von Rate-Limits.

Aktuelles Paket: `special_agents/ExtremeCloud-XIQ/mkp/xiq_cloud_agent-0.4.5.mkp`.
Details in der [Anleitung zum XIQ-Agent](special_agents/ExtremeCloud-XIQ/README.md).

### CVE-Scanner

Läuft direkt auf dem Checkmk-Server und liest die Inventory-Daten aus dem Dateisystem. Es braucht weder HTTP-Aufrufe
noch einen API-User, und es funktioniert mit mehreren Sites.

* Ergebnis als Services: **CVE Scan** je Host und **CVE Scanner Run** für den Lauf selbst
* Schwellen für KEV, Critical und High sowie für das Alter des Scans
* Unvollständige Prüfungen (API-Ausfall) werden als UNKNOWN gemeldet statt als OK
* Distro-Revision wird mitgeprüft, das reduziert Fehlalarme

Siehe [README](cmk_cve_scanner/README.md), [INSTALL](cmk_cve_scanner/INSTALL.md), [USAGE](cmk_cve_scanner/USAGE.md)
und [Check-Beschreibung](cmk_cve_scanner/cmk25/CHECKMK_CHECK.md).

### Dashboard-Werkzeuge

Der **Zeitraum-Regler** löst ein Problem, das Checkmk selbst nicht löst: Ein Dashboard mit vielen Graphen lässt sich
nicht mit einem Klick auf einen anderen Zeitraum stellen. Der Regler ist ein einzelnes HTML-Widget ohne Abhängigkeiten.
Der **Universal-Link** ersetzt die in 2.5 entfernte klassische Dashlet-API durch die `IFrameDashlet`-Schnittstelle.

---

## Struktur

```text
CMK-exchange/
├── special_agents/        Special Agents (XIQ, Tank-Spion, Login Check)
├── cmk_cve_scanner/       CVE-Scanner für das Inventory
├── dashlets/              Dashboard-Erweiterungen
├── snapins/               Seitenleisten-Erweiterungen
├── helper_scripts/        Entwicklungs- und Betriebshilfen (bash, python, OrbVis)
├── guideline/             Leitfäden für Exchange-Pakete (siehe unten)
├── ZIP-Line/              Ältere Archive und Entwürfe
└── dev-env.md             Entwicklungsumgebung mit WSL2, Docker und VS Code
```

Fast jede Erweiterung hat einen Ordner `cmk25/` für Checkmk 2.5. Dort liegt der aktuelle Stand.

---

## Installation

### Als MKP (Special Agents)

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
  `cmk.rulesets.v1`, `cmk.server_side_calls.v1`). Die Leitfäden unter [guideline/](guideline/) beschreiben die Konventionen.

### Leitfäden

| Thema | Datei |
| --- | --- |
| Special Agents | [guideline_special.md](guideline/guideline_special.md) |
| SNMP-Checks | [guideline_snmp_check.md](guideline/guideline_snmp_check.md) |
| Dashlets | [guideline_dashlets.md](guideline/guideline_dashlets.md) |
| Snapins | [guideline_snapin.md](guideline/guideline_snapin.md) |
| Benachrichtigungen | [guideline_notifications.md](guideline/guideline_notifications.md) |
| Spool-Dateien | [guideline_spool.md](guideline/guideline_spool.md) |
### Betriebsanleitungen

Diese beiden Dokumente sind keine Entwicklungsleitfäden, sondern Anleitungen für den Betrieb:

| Thema | Datei |
| --- | --- |
| Synthetic Monitoring mit Robotmk | [guideline_robotmk.md](guideline/guideline_robotmk.md) |
| rsyslog-Server unter Debian 13 | [guideline_rsyslog_deb.md](guideline/guideline_rsyslog_deb.md) |

---

## Lizenz

Alle Erweiterungen stehen unter der **GNU General Public License v2 (GPLv2)**, siehe [LICENSE](LICENSE).

---

**Autor:** [Bernd Holzhauer](https://github.com/bh2005)
