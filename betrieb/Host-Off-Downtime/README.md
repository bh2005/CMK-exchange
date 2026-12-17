# Downtime for switched off hosts

Aktiver Check für Geräte, die oft einfach abgeschaltet werden: Arbeitsplätze, Notebooks, Laborgeräte, Testaufbauten.
Ist so ein Host länger als eine einstellbare Zeit DOWN, bekommt er eine Downtime, auf Wunsch mit allen seinen
Diensten. Ist er wieder UP, verschwindet sie. Die Geräte werden über Hostnamen, Host-Labels und/oder Host-Tags ausgewählt.

![Checkmk](https://img.shields.io/badge/Checkmk-2.5-green) ![Typ](https://img.shields.io/badge/Typ-Active%20Check%20(MKP)-blue)

## Warum ein aktiver Check und keine Notification

Eine Lösung als Benachrichtigungsskript kann das nicht zuverlässig:

- Beim Abschalten kommt **eine** DOWN-Benachrichtigung, zu dem Zeitpunkt ist der Host erst Sekunden down.
  Eine Schwelle wie „länger als 15 Minuten“ lässt sich so nicht prüfen.
- Während einer Downtime unterdrückt Checkmk auch die RECOVERY-Benachrichtigung. Ein Skript, das die
  Downtime beim Wiedereinschalten entfernen soll, wird nie aufgerufen.

Der Check läuft dagegen in jedem Prüfintervall, unabhängig von Benachrichtigungen.

## So arbeitet er

In jedem Intervall fragt der Check über die REST-API der Site ab:

1. alle Hosts, die nicht UP sind oder in einer Downtime stehen
2. alle Downtimes, die er selbst gesetzt hat (Kommentar beginnt mit `host_off_downtime:`)

Für jeden Host gilt die erste Regel, deren Bedingungen alle zutreffen:

| Host | Aktion |
| --- | --- |
| DOWN (harter Zustand) länger als *DOWN for at least* | Downtime für Host und, falls gewählt, alle Dienste |
| DOWN, eigene Downtime endet in weniger als 1 Stunde | Downtime wird verlängert |
| DOWN, aber noch kürzer als die Mindestzeit, oder weicher Zustand | warten |
| DOWN, eigene Host-Downtime vorhanden, die der Dienste fehlt | Dienst-Downtime wird nachgesetzt |
| DOWN mit einer Downtime von jemand anderem | nichts tun |
| DOWN länger als *Obergrenze × Länge der Downtime* | keine Downtime mehr, der Host erscheint wieder als Problem |
| UP | eigene Downtimes von Host und Diensten entfernen |
| passt auf keine Regel mehr (Regel geändert) | eigene Downtimes entfernen |

Von Hand gesetzte Downtimes werden nie verändert oder gelöscht.

Entfernt wird zuerst, danach gesetzt. Damit der Check nicht in das Zeitlimit für aktive Checks (60 s) läuft,
beginnt er nach 40 Sekunden keine neue Aktion mehr. Der Rest wird als *postponed* angezeigt und im nächsten
Intervall erledigt.

UNREACHABLE (ein Parent ist down) ist meist ein Netzwerkproblem und kein abgeschaltetes Gerät. Diese Hosts
werden nur behandelt, wenn die Regel das ausdrücklich erlaubt.

Der Check spricht die REST-API der Site an. Auf der Zentral-Site einer verteilten Umgebung deckt er damit
die Hosts aller Sites ab, es reicht also ein Check.

## Installation

1. `mkp/host_off_downtime-1.2.0.mkp` installieren (*Setup > Maintenance > Extension packages*)
2. Einen Automationsbenutzer verwenden oder anlegen, der Hosts sehen und Downtimes auf Hosts und Diensten
   setzen und löschen darf. Das Secret am besten im Passwortspeicher ablegen.

## Einrichten

**Setup > Services > Other services > Downtime for switched off hosts**, die Regel einem einzigen Host
zuweisen, am besten dem Checkmk-Server selbst.

| Parameter | Bedeutung |
| --- | --- |
| Service name of this check | Name des Dienstes, Standard *Host off downtime* |
| Checkmk URL | leer lassen für die lokale Site |
| Automation user / secret | Zugang zur REST-API |
| Dry run | nur anzeigen, was passieren würde, zum Ausprobieren neuer Regeln |
| Rules | eine oder mehrere Regeln, die erste passende gilt |

Pro Regel:

| Parameter | Bedeutung | Standard |
| --- | --- | --- |
| Host name contains | regulärer Ausdruck, irgendwo im Hostnamen gesucht | – |
| Host labels | Labels als `key:value`, alle müssen passen | – |
| Host tags | Tags als `tag_gruppe:tag_id`, alle müssen passen | – |
| Except host names containing | Ausnahmen | – |
| DOWN for at least | Mindestzeit im Zustand DOWN | 15 min |
| Length of the downtime | Laufzeit, wird vor dem Ende verlängert | 7 Tage |
| Give up after this many downtime lengths | Obergrenze: so viele Downtime-Längen nach dem Ausfall ist Schluss, `0` = ohne Grenze | 3 |
| Put the services into the downtime too | auch alle Dienste in die Downtime | ja |
| Also when UNREACHABLE | auch UNREACHABLE behandeln | nein |
| Comment | Text nach `host_off_downtime:` | *switched off* |

### Beispiele für Hostnamen

| Ausdruck | trifft |
| --- | --- |
| `-(ws\|nb)\d` | `muc-ws012`, `ber-nb7` |
| `^lab-` | `lab-scope1`, `lab-psu2` |
| `(?i)kiosk` | `Kiosk-Eingang`, `infokiosk3` |

### Auswahl über Labels und Tags

Jede Regel braucht mindestens eine der drei Bedingungen. Mehrere Bedingungen und mehrere Einträge werden mit
UND verknüpft, für ein ODER legt man mehrere Regeln an.

| Bedingung | trifft |
| --- | --- |
| Label `cmk/os_family:windows` + Name `-nb\d` | Windows-Notebooks |
| Tag `criticality:test` | alle Testsysteme |

Bei Tags zählen die IDs aus *Setup > Tags*, nicht die angezeigten Titel.

## Damit gar keine Benachrichtigung rausgeht

Die Downtime greift erst nach der Mindestzeit. Damit die DOWN-Benachrichtigung beim Abschalten nicht
vorher rausgeht, für dieselben Hosts die Regel **Delay host notifications** (*Setup > Hosts > Host monitoring
rules*) etwas länger als die Mindestzeit setzen, z. B. 20 Minuten bei 15 Minuten Mindestzeit:

- Gerät ist nach 5 Minuten wieder an: keine Benachrichtigung, keine Downtime
- Gerät bleibt aus: nach 15 Minuten kommt die Downtime, die verzögerte Benachrichtigung entfällt

Bei den Diensten ist nichts zu tun, Checkmk benachrichtigt nicht über Dienste eines Hosts, der DOWN ist.

Die Hosts lassen sich in der Regel per Hostname auswählen: unter *Explicit hosts* einen Eintrag mit `~` am
Anfang, z. B. `~.*-(ws|nb)\d`. Benachrichtigungen über Beginn und Ende von Downtimes schließen Sie bei Bedarf
in den Benachrichtigungsregeln aus.

## Ausgabe

```text
1 switched off hosts in downtime, 1 set, 1 removed, 1 waiting
lab-x: UP again, downtime removed (rule 2)
pc-ws01: DOWN for 20 min, downtime set until 2026-12-23 23:35 (rule 1)
pc-ws02: DOWN for 3 min, waiting (rule 1)
```

Metriken: `in_downtime`, `scheduled`, `removed`, `waiting`, `foreign`, `expired`, `postponed`, `errors`. Schlägt eine Aktion fehl,
wird der Dienst CRIT. Ist die REST-API nicht erreichbar, wird er UNKNOWN.

## Dateien

| Pfad | Zweck |
| --- | --- |
| `cmk25/.../host_off_downtime/libexec/check_host_off_downtime` | der Check |
| `cmk25/.../host_off_downtime/server_side_calls/active_check.py` | baut die Kommandozeile aus der Regel |
| `cmk25/.../host_off_downtime/rulesets/active_check.py` | Regel *Downtime for switched off hosts* |
| `mkp/host_off_downtime-1.2.0.mkp` | Paket für Checkmk 2.5 |

`cmk25/...` steht für `cmk25/local/lib/python3/cmk_addons/plugins`.

Der Aufbau von REST-Client und Regel-Weitergabe folgt `auto_downtime` von Kuhn & Rueß
([kuhn-ruess/Checkmk-Checks](https://github.com/kuhn-ruess/Checkmk-Checks)), das Dienste anhand ihrer Ausgabe behandelt.
Dieses Paket ersetzt den Ansatz *auto_downtime* in `CMK-Checks/notifications`.
