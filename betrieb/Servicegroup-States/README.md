# Service Group States (korrigiert)

Macht aus jeder Checkmk-Service-Gruppe einen eigenen Dienst *Service Group …*. Der schlägt Alarm, wenn ein
Mitglied, eine Anzahl, ein Anteil oder alle Mitglieder der Gruppe ein Problem haben oder stale sind.

![Checkmk](https://img.shields.io/badge/Checkmk-2.4%20%2F%202.5-green) ![Typ](https://img.shields.io/badge/Typ-Special%20Agent%20(MKP)-blue)

Das Paket stammt von Kuhn & Rueß ([kuhn-ruess/Checkmk-Checks](https://github.com/kuhn-ruess/Checkmk-Checks),
`servicegroup_states` 1.0.0). Version 1.1.0 hier behebt Fehler, die in 1.0.0 nachweisbar falsche Ergebnisse
liefern, und ist als Pull Request für das Original vorbereitet
([PR-kuhn-ruess.md](PR-kuhn-ruess.md), englisch). Paketname und Regeln sind gleich, 1.1.0 lässt
sich über 1.0.0 installieren, bestehende Regeln bleiben gültig.

## Was 1.1.0 anders macht

| Problem in 1.0.0 | Beispiel | 1.0.0 | 1.1.0 |
| --- | --- | --- | --- |
| Nicht gezählte Mitglieder (Downtime, quittiert) bleiben in der Gruppengröße | Modus *alle*: 3 Webserver, einer in Wartung, zwei CRIT | OK | CRIT |
| | Modus *50 %*: 10 Mitglieder, 6 in Wartung, 3 der übrigen 4 CRIT | OK | CRIT |
| Der Gruppen-Dienst zählt sich selbst, wenn er Mitglied seiner Gruppe ist | alle Mitglieder wieder OK, Gruppen-Dienst war CRIT | bleibt CRIT | OK |
| Nicht erreichbare Site in verteilter Umgebung fällt nicht auf | eine von zwei Sites aus | OK mit halben Zahlen | WARN, Site wird genannt |
| Kein TLS für Livestatus über TCP | Remote-Site mit verschlüsseltem Livestatus | keine Verbindung | `tls:<host>:<port>` |
| Abgeschaltete Geräte machen die Gruppe gelb | 1 von 40 PCs aus, ohne Downtime | WARN | OK mit *Ignore members on hosts which are not UP* |

Neu ist außerdem die Metrik `servicegroup_services_ignored`: wie viele Mitglieder gerade nicht gezählt werden.

## So arbeitet er

Der Spezial-Agent läuft auf dem Checkmk-Server und stellt pro Site zwei Livestatus-Abfragen, egal wie viele
Gruppen es sind:

1. alle Service-Gruppen, deren Name auf ein Muster passt, mit Größe und Zustandsverteilung
2. alle Mitglieder dieser Gruppen, die nicht OK, stale oder noch nicht geprüft sind, dazu die Mitglieder in
   einer Downtime, auf einem Host, der nicht UP ist, und die eigenen *Service Group*-Dienste

Gesunde Mitglieder außerhalb davon werden nicht übertragen. Der Check zieht alle Mitglieder, die er nicht
zählt, von der Gruppengröße ab und wertet die Auslöser auf den übrigen aus.

## Installation

1. `mkp/servicegroup_states-1.1.0.mkp` installieren (*Setup > Maintenance > Extension packages*)
2. Einen Host für die Checkmk-Site anlegen, ohne Checkmk-Agent, nur Spezial-Agenten (*API integrations*)
3. Regel *Setup > Agents > Other integrations > Checkmk service group states* für diesen Host, mindestens ein
   Muster eintragen
4. Service-Erkennung starten. Damit neue Gruppen von selbst dazukommen, für den Host die regelmäßige
   Service-Erkennung einschalten.

## Einrichten

### Spezial-Agent

| Parameter | Bedeutung |
| --- | --- |
| Service group patterns | reguläre Ausdrücke, irgendwo im Gruppennamen gesucht, `.*` für alle Gruppen |
| Staleness factor | ab diesem Wert gilt ein Mitglied als stale, Standard 1,5 |
| Livestatus sockets | leer für die lokale Site, sonst je Site ein Pfad, `tcp:<host>:<port>` oder `tls:<host>:<port>` |
| Livestatus timeout | Standard 30 s |

Bei `tls:` wird die Zertifikatskette gegen `$OMD_ROOT/var/ssl/ca-certificates.crt` geprüft, also gegen die
CAs, denen die Site bei ihren Remote-Sites vertraut. Der Hostname wird nicht geprüft, das Zertifikat ist auf
den Site-Namen ausgestellt.

Die Muster gehen als Livestatus-Filter `~` an den Kern und werden dort ausgewertet, nicht in Python. Groß-
und Kleinschreibung zählen.

### Check-Parameter

Regel *Setup > Service monitoring rules > Checkmk service group states*:

| Parameter | Bedeutung | Standard |
| --- | --- | --- |
| Alarm on members in a problem state | Zustände, Auslöser, resultierender Zustand | CRIT und UNKNOWN, ein Mitglied, CRIT |
| Alarm on stale members | Auslöser, resultierender Zustand | ein Mitglied, WARN |
| Only count hard states | weiche Zustände nicht zählen | an |
| Ignore acknowledged members | quittierte Mitglieder nicht zählen | aus |
| Ignore members in downtime | Mitglieder in Downtime nicht zählen, auch bei Host-Downtime | an |
| Ignore members on hosts which are not UP | Mitglieder auf DOWN- oder UNREACHABLE-Hosts nicht zählen | aus |
| State when a site could not be queried | Zustand bei unvollständigen Zahlen | WARN |
| State when the service group is empty | Zustand bei leerer Gruppe | WARN |

Auslöser: *ein Mitglied*, *alle Mitglieder*, *mindestens n* oder *mindestens x %*. „Alle“ und „Prozent“
beziehen sich auf die gezählten Mitglieder. Problem- und Stale-Auslöser gelten unabhängig voneinander, der
schlechtere Zustand gewinnt.

## Abgeschaltete Geräte

Für Gruppen mit Arbeitsplätzen, Notebooks oder Laborgeräten gibt es zwei Wege:

- **[Host-Off-Downtime](../Host-Off-Downtime/)**: abgeschaltete Geräte bekommen nach einer Mindestzeit eine
  Downtime. *Ignore members in downtime* (Standard) nimmt sie dann aus der Gruppe. Vorteil: sie verschwinden
  auch aus den Problemansichten.
- **Ignore members on hosts which are not UP**: wirkt sofort, ohne Downtime. Vorsicht bei Gruppen, in denen
  ein ausgefallener Host ein echtes Problem ist, der fällt dann ebenfalls aus der Zählung.

## Hinweise

- Eine Gruppe ohne Mitglieder gibt es in Livestatus nicht. Ihr Dienst meldet dann *item not found* (UNKNOWN),
  nicht den Zustand für leere Gruppen. Ist zugleich eine Site nicht erreichbar, nennt der Dienst sie.
- Ein Mitglied, das in mehreren überwachten Gruppen steht, zählt in jeder davon.
- *Service Group*-Dienste zählen nie, auch nicht in anderen überwachten Gruppen.
- Für verschachtelte Logik (Gruppe A ist kaputt, wenn B und C kaputt sind) ist Checkmk BI das bessere Werkzeug.

## Dateien

| Pfad | Zweck |
| --- | --- |
| `cmk25/.../servicegroup_states/libexec/agent_servicegroup_states` | Spezial-Agent, Livestatus-Client ohne Checkmk-Importe |
| `cmk25/.../servicegroup_states/server_side_calls/agent.py` | Kommandozeile des Agenten aus der Regel |
| `cmk25/.../servicegroup_states/rulesets/agent.py` | Regel für den Spezial-Agenten |
| `cmk25/.../servicegroup_states/rulesets/check_parameters.py` | Regel für die Check-Parameter |
| `cmk25/.../servicegroup_states/agent_based/servicegroup_states.py` | Parser, Erkennung und Check |
| `cmk25/.../servicegroup_states/graphing/servicegroup_states.py` | Metriken, Graph, Perf-O-Meter |
| `cmk25/.../servicegroup_states/checkman/servicegroup_states` | Handbuchseite |
| `mkp/servicegroup_states-1.1.0.mkp` | Paket für Checkmk 2.4 und 2.5 |
| `PR-kuhn-ruess.md` | Text des Pull Requests an Kuhn & Rueß, erste Zeile ist der Titel |

`cmk25/...` steht für `cmk25/local/lib/python3/cmk_addons/plugins`. Lizenz GPL, wie das Original.
