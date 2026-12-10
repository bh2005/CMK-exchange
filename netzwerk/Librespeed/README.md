# LibreSpeed Speedtest für Checkmk

Misst regelmäßig die **reale Geschwindigkeit eines Standorts** zu einem eigenen oder öffentlichen
[LibreSpeed](https://github.com/librespeed/speedtest)-Server und zeigt sie in Checkmk als Service
**LibreSpeed Speedtest**: Download, Upload, Latenz, Jitter und Verlust, mit Graphen und Schwellen in der GUI.

![Checkmk](https://img.shields.io/badge/Checkmk-2.5-green) ![License](https://img.shields.io/badge/license-GPLv2-blue)

![Service LibreSpeed Speedtest in Checkmk](screenshots/service.png)

```
Standort-Server (Linux)                      Checkmk-Server
┌──────────────────────────┐   Agent        ┌────────────────────────────────┐
│ plugins/300/             │ ─────────────▶ │ agent_based  Auswertung        │
│ librespeed_speedtest     │  JSON-Sektion  │ rulesets     Schwellen (GUI)   │
└───────────┬──────────────┘                │ graphing     Graphen           │
            │ HTTP                          └────────────────────────────────┘
            ▼
   LibreSpeed-Server  (backend/garbage.php, backend/empty.php)
```

## Warum nicht `librespeed-cli`?

Das Plugin braucht nur **Python 3 (≥ 3.6) aus der Standardbibliothek**. Es muss kein Binary von GitHub auf jeden
Standort-Server, und die Messlast ist klar begrenzt (siehe unten). Es spricht dieselben Endpunkte an wie der
LibreSpeed-Webclient.

## Installation

### Variante A: MKP (empfohlen)

`mkp/librespeed_speedtest-1.1.0.mkp` enthält Check, Regelwerk, Graphen, Hilfeseite **und** das Agentenplugin
(unter `agents/plugins/`, kann mit der Agent-Bakery verteilt werden).

```bash
# als Site-Benutzer auf dem Checkmk-Server
mkp add librespeed_speedtest-1.1.0.mkp
mkp enable librespeed_speedtest
omd restart automation-helper    # neue Plugins sichtbar machen
```

Das Agentenplugin kommt danach entweder über die Bakery auf die Standort-Server, oder du installierst es von Hand wie
in Variante B, Schritt 1. Die Konfigurationsdatei `/etc/check_mk/librespeed_speedtest.cfg` (siehe unten) legst du
in beiden Fällen selbst an.

### Variante B: Dateien von Hand

**1. Auf dem Standort-Server** (Linux mit Checkmk-Agent, als root):

```bash
cd agent/
bash install.sh                       # legt das Plugin in /usr/lib/check_mk_agent/plugins/300/ ab
vi /etc/check_mk/librespeed_speedtest.cfg   # Eintrag "server" auf den eigenen LibreSpeed-Server setzen
python3 /usr/lib/check_mk_agent/plugins/300/librespeed_speedtest --no-delay   # Testlauf
```

Der Agent führt das Plugin asynchron alle 300 s aus (Verzeichnis `plugins/300`), der Agent selbst wird nicht blockiert.

**2. Auf dem Checkmk-Server** (als Site-Benutzer; entfällt bei Variante A):

```bash
cp -r cmk25/local/lib/python3/cmk_addons ~/local/lib/python3/
omd restart automation-helper    # neue Plugins sichtbar machen
cmk -O                           # Konfiguration neu laden (bei Bedarf cmk -R)
```

Danach beim Host die Service-Discovery ausführen: **LibreSpeed Speedtest** erscheint als neuer Service.

**3. Schwellen** (bei beiden Varianten): *Setup → Services → Service monitoring rules → „LibreSpeed Speedtest"*. Download und Upload als
Untergrenze, Latenz, Jitter und Verlust als Obergrenze, dazu der Status bei nicht erreichbarem Server.
Ohne Regel wird nur gemessen und gezeichnet.

## Anforderungen an den LibreSpeed-Server

Gebraucht werden `backend/garbage.php` (Download, `ckSize` in MB) und `backend/empty.php` (Upload und Ping).
Das ist das Standardlayout des LibreSpeed-Webclients (Pfad über `path` einstellbar).

> **Hinweis zur Absicherung:** Der Server ist ein Webserver mit Telemetrie-Datenbank. Prüfe, dass `.git/`,
> die SQLite-Datei und das Verzeichnislisting nicht von außen erreichbar sind (`Options -Indexes`, `.git` sperren,
> Datenbank außerhalb des Webroots ablegen). Für die Messung genügen die beiden Endpunkte oben.

## Messlast und Genauigkeit

* Je Richtung begrenzt **die Zeit** (`duration_s`, Standard 5 s) **und** eine **Byte-Obergrenze** (`max_mb_per_direction`,
  Standard 40 MB). Was zuerst erreicht wird, beendet die Messung. Im Mittel entspricht das etwa 1–3 Mbit/s je Richtung.
* Die Einschwingzeit (`grace_s`, Standard 1 s, TCP-Slow-Start) wird nicht mitgezählt. Wird die Obergrenze auf sehr
  schnellen Leitungen vorher erreicht, gilt das ganze Fenster. Auf Gigabit-Strecken ist das Ergebnis dadurch
  ungenau, auf WAN-Strecken bis einige hundert Mbit/s passt es.
* Der Upload zählt Bytes beim Senden mit kleinem Sendepuffer (64 KB), damit die Leitung und nicht der Puffer gemessen wird.
* Eine Sperrdatei verhindert zwei gleichzeitige Läufe. Eine zufällige Startverzögerung (`start_delay_max_s`) verteilt
  Messungen vieler Standorte über die Zeit.
* Messung standardmäßig über **HTTP ohne TLS und ohne Proxy** (absichtlich: kein Handshake-Anteil, keine Proxy-Pufferung). Für die Internet-Geschwindigkeit siehe unten.

### Gegen einen öffentlichen Server messen (HTTPS, Proxy)

```ini
[speedtest]
server = speedtest.example.net
path = /backend
https = yes
proxy = proxy.example.com:8080   # nur falls nötig
```

Über einen Proxy misst der Check den Weg, den auch die Benutzer nehmen, nicht die reine Leitung. Öffentliche Server (Liste auf [librespeed.org](https://librespeed.org/)) werden freiwillig betrieben: Plugin dafür nach `plugins/3600` (stündlich) statt `plugins/300` legen. Je Host läuft ein Messziel.

## Dateien

| Pfad | Zweck |
| --- | --- |
| `mkp/librespeed_speedtest-1.1.0.mkp` | fertiges Paket (Checkmk 2.5) |
| `screenshots/service.png` | Service-Ansicht, Messung gegen einen öffentlichen Server (Hostname unkenntlich gemacht) |
| `agent/librespeed_speedtest.py` | Agentenplugin (Messung, JSON-Sektion `librespeed_speedtest`) |
| `agent/librespeed_speedtest.cfg.example` | Beispielkonfiguration (`/etc/check_mk/librespeed_speedtest.cfg`) |
| `agent/install.sh` | Installer für den Standort-Server |
| `cmk25/local/lib/python3/cmk_addons/plugins/librespeed_speedtest/` | Checkmk-Seite: `agent_based`, `rulesets`, `graphing` |

## Stand und Grenzen

* Geschrieben für Checkmk **2.5** (Check API v2, Rulesets/Graphing API v1). Getestet mit 2.5.0p18: Plugin-Code
  importiert und die Prüflogik gegen alle Fälle (Schwellen, Server nicht erreichbar, veraltete Messung, unvollständige
  Messung, kaputte Ausgabe). Auf einer Test-Site installiert, per Discovery gefunden, Regelseite und Graphen in der GUI geprüft. Getestet im LAN (HTTP) und gegen öffentliche Server über das Internet (HTTPS mit Proxy), noch nicht produktiv ausgerollt.
* Nur Linux auf der Messseite. Windows bräuchte eine eigene Variante.
* Die Messung zeigt die Strecke vom Standort-Server zum konfigurierten LibreSpeed-Server. Die Internetanbindung
  misst sie nur, wenn dieser Server im Internet steht.

## Änderungen

**1.1.0**
* HTTPS (`https = yes`) und HTTP-Proxy (`proxy = host:port`), damit auch öffentliche Server messbar sind
* Service-Zusammenfassung nennt den Server
* Perf-O-Meter zeigt Download (oben) und Upload (unten), Mbit/s ohne Nachkommastellen
* Längerer Messtakt (z. B. `plugins/3600`) gilt nicht mehr nach 20 Minuten als veraltet
* Fehler behoben: Kommentare hinter Werten in der Konfigurationsdatei führten zum Absturz
