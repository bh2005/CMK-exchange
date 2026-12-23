
# Checkmk Special Agent: ExtremeCloudIQ (XIQ)

Dieses Paket bietet eine  Integration für **Extreme Networks CloudIQ**. Es überwacht sowohl die globale Cloud-Instanz als auch alle verwalteten Access Points (APs) mithilfe der XIQ REST-API.

**Repository:** [bh2005/CMK-exchange](https://github.com/bh2005/CMK-exchange/tree/main/netzwerk/ExtremeCloud-XIQ)

## Highlights

* **Vollautomatisch**: Access Points werden via Piggyback erkannt. Dank `cmk_host_attributes` wird die IPv4-Adresse automatisch von der Cloud an den Checkmk-Host übertragen.
* **Deep Monitoring**: Detaillierte Radio-Metriken (2.4/5/6 GHz), SSID-Auslastung und Topologie-Daten (LLDP/CDP).
* **API-Schonend**: Integriertes JWT-Caching und Handling von Rate-Limits.

---

## 1. Installation

1. MKP-Paket (`mkp/xiq_cloud_agent-0.4.8.mkp`, Checkmk 2.5.0 oder neuer) herunterladen oder aus dem Repo bauen. Ein Update wird einfach über die alte Version installiert, Regeln müssen nicht angepasst werden.
2. Installation via GUI (**Setup > Extensions**) oder CLI:
```bash
mkp add xiq_cloud_agent-0.4.8.mkp
mkp enable xiq_cloud_agent 0.4.8

```



## 2. Einrichtung des Special Agents

1. **Zentraler API-Host**: Erstelle einen Host (z. B. `XIQ_Cloud_Connector`) mit **IP Address Family: No IP** und **No agent**.
2. **Regel erstellen**: Gehe zu **Setup > Agents > VM, Cloud, Container > ExtremeCloudIQ (XIQ) – Special Agent**.
* Hinterlege deine **XIQ-Zugangsdaten**.
* Wähle optional aus, welche Daten (Radios, Clients, Neighbors) abgerufen werden sollen.
* Weise die Regel dem `XIQ_Cloud_Connector` zu.



### Abfrageintervall

Checkmk startet den Special Agent standardmäßig jede Minute. Ein Lauf braucht je nach Anzahl der APs weit über 100 API-Aufrufe, das Standardkontingent eines XIQ-Accounts sind 7500 Aufrufe pro Stunde. Für den XIQ-Host daher per Regel **Normal check interval** mindestens **5 Minuten** einstellen.

### Getrennte Access Points

APs, die offline gehen, liefern weiter Daten und werden kritisch, wenn sie in den letzten 30 Tagen verbunden waren (Einstellung **Monitor disconnected APs for (days)**: `0` = ohne Altersgrenze, `-1` = nur verbundene APs). Nie verbundene Geräte werden übersprungen. Zustand und Schwellwerte lassen sich in der Regel **XIQ AP Status – parameters** anpassen.

---

## 3. Dynamische Host-Konfiguration (DHM)

Um die APs nicht manuell anlegen zu müssen:

1. Gehe zu **Setup > Hosts > Dynamic host management**.
2. Erstelle eine neue Verbindung mit dem Connector **Piggyback data**.
3. **Wichtig**: Der Agent überträgt die IP-Adresse automatisch. In den Attributen der DHM-Verbindung sollte **Checkmk agent / API integrations** auf **No agent** stehen.

### Switches per DHM anlegen (optional)

Mit der Option **Piggyback hosts for switches** (standardmäßig aus) meldet der Agent verbundene Switches an die DHM, damit eine DHM-Verbindung fehlende Switches anlegen kann, z. B. als SNMP-Hosts. Ein Gerät wird gemeldet, wenn

* es in XIQ als verbunden gemeldet wird,
* die XIQ-Gerätefunktion `SWITCH` ist,
* der Gerätename per DNS auf die von XIQ gemeldete IP-Adresse auflöst und
* der Name mit `sw-` oder `sw_` beginnt (Groß-/Kleinschreibung egal).

Der Eintrag meldet nur den Host an, er fügt bestehenden Hosts keine Services hinzu.

**Namensmuster anpassen:** Das Muster ist fest im Agent hinterlegt, als regulärer Ausdruck in der Konstante `_SWITCH_NAME` in der Datei `libexec/agent_xiq` (auf der Site: `~/local/lib/python3/cmk_addons/plugins/xiq/libexec/agent_xiq`):

```python
_SWITCH_NAME = re.compile(r"^sw[-_][A-Za-z0-9._-]+$", re.IGNORECASE)
```

Für andere Namensschemata ändern, z. B. `r"^(sw|switch)[-_][A-Za-z0-9._-]+$"`. Die Änderung gilt ab dem nächsten Agentenlauf, ein MKP-Update überschreibt die Datei wieder.

---

## 4. Host-Status & Aktiver IPv4-Ping

Da APs oft via Piggyback überwacht werden, "erben" sie den Status des API-Abfragers. Um die **echte Erreichbarkeit** im LAN zu prüfen, nutzt dieses Plugin die mitgelieferte IPv4-Adresse für einen aktiven Check:

### Schritt A: Host-Check-Kommando umstellen

1. Gehe zu **Setup > Host monitoring rules > Host Check Command**.
2. Erstelle eine Regel für die AP-Hosts (nutze z. B. das Label `tag_xiq_ap:yes`, das der Agent automatisch setzt).
3. Wähle **Use a custom check plugin** -> **Check ICMP echo request (PING)**.

### Schritt B: Aktiven Ping-Service konfigurieren

1. Gehe zu **Setup > Services > HTTP, TCP, Email, ... > Check ICMP Echo Request (PING)**.
2. Erstelle eine neue Regel.
3. **Wichtig**: Setze **IP address family** auf **IPv4**.
4. Wähle bei **Address to check**: **IP address of the host (IPv4)**.
* *Resultat: Checkmk nutzt die vom Agenten via `cmk_host_attributes` gesetzte IP-Adresse für einen realen Ping-Check.*



---

## 5. Verfügbare Check-Plugins

| Plugin | Beschreibung |
| --- | --- |
| **XIQ AP Status** | Verbunden/getrennt, Uptime und Clients des Access Points. |
| **XIQ AP Uptime** | Uptime des APs, WARN/CRIT bei kurzer Uptime (Standard: unter 6 h bzw. 1 h). |
| **XIQ AP Clients** | Clients des APs gesamt und je Band, optionale Schwellwerte. |
| **XIQ Radio %s** | Metriken pro Band (2.4/5/6 GHz): Clients, Kanäle, TX-Power. |
| **XIQ SSID %s** | Anzahl der Clients pro ausgestrahlter SSID. |
| **XIQ BSSID %s** | BSSID je SSID und Band, nur wenn per Discovery-Regel **XIQ BSSID discovery** ausgewählt. |
| **XIQ AP %s Neighbors** | LLDP/CDP-Nachbarschaftsinformationen (Switchport-Anbindung). |
| **XIQ API Rate Limits** | Verbleibendes API-Kontingent (aus dem `RateLimit`-Header, Kontingent aus `GET /account/home`, sonst 7500/h angenommen). UNKNOWN ohne Header. |
| **XIQ API Usage** | API-Calls des letzten Agent-Laufs (inkl. 429 und Fehler) und Top-Endpoints. |
| **XIQ Summary** | Globale Statistiken: Anzahl APs und Clients (je Band), Switches und weitere Geräte in XIQ. |

Zusätzlich schreibt das Paket Inventardaten in die HW/SW-Inventur: Geräte (`extreme.ap`, `extreme.sw`, `extreme.misc`), Radios und BSSIDs (`extreme.ap_radios`, `extreme.ap_bssids`), aktive Clients (`extreme.clients`) sowie LLDP/CDP-Nachbarn (`networking.lldp_infos`). Für alle Checks und Inventar-Plugins gibt es Man-Pages (`cmk --man xiq_bssid`).

---

## 6. Debugging

Falls die automatische IP-Zuweisung oder die Daten nicht wie gewünscht erscheinen, teste den Agenten auf der Konsole:

```bash
# Als Site-User:
~/local/lib/python3/cmk_addons/plugins/xiq/libexec/agent_xiq --url https://api.extremecloudiq.com --username 'USER' --password 'PASS' --host 'XIQ_Cloud_Connector' | grep -A3 cmk_host_attributes

```

Prüfe, ob die Sektion `<<<cmk_host_attributes:sep(0)>>>` die korrekte `ipaddress=...` Zeile für deine APs ausgibt.

---

## 7. Änderungen

Ausführlich: [Changelog.md](Changelog.md).

**0.4.8**

* Das XIQ-Passwort wird über den Passwortspeicher von Checkmk übergeben (`--password-id`) und steht nicht mehr im Klartext in der Prozessliste. `--password` bleibt nur zum Debuggen auf der Kommandozeile.

**0.4.7**

* Piggyback-Hosts für Switches bekommen dieselben XIQ-Labels wie die APs: `xIq/device_type` (= `switch`), `xIq/model`, `xIq/location`, `xIq/connectivity`.

**0.4.6**

* Neue Option **Piggyback hosts for switches** (siehe Abschnitt 3), Namensmuster `_SWITCH_NAME`.
* Neue Inventar-Oberfläche: Tabelle **Extreme > AP BSSIDs** mit eigener Ansicht und Suchansicht.
* Man-Pages für alle Checks und Inventar-Plugins, auch für BSSID und API Usage.
* Aktualisierungen bei Graphing und Server-Side-Call.

**0.4.5**

* Getrennte APs werden gemeldet, AP-Status-Regelparameter greifen, Kontingent aus `/account/home`, fehlender Rate-Limit-Header ergibt UNKNOWN, Graphing-Import für Checkmk 2.5 behoben.

---

**Lizenz:** GPLv2

**Autor:** Bernd Holzhauer
