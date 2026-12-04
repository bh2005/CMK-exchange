# OrbVis-Board-Generator

Erzeugt aus einer Checkmk-**Hostgruppe** oder einem **Host-Label** ein statisches
[OrbVis](https://github.com/makanakoeln/orbvis)-Board als Startpunkt, das man anschließend
von Hand anordnet. Getestet mit OrbVis 0.7.0 und Checkmk 2.5.0p18.

## Was entsteht

- Blöcke je Geräteklasse (Router, Firewalls, WLAN-Controller, Switches, USV, Umgebung, Sonstige)
- Switches zusätzlich unterteilt nach dem Namensteil hinter dem gemeinsamen Präfix
- Beschriftung ohne das gemeinsame Präfix
- Access Points und sehr große Klassen als **ein** Sammelobjekt (dynamische Gruppe)

Linien zwischen den Geräten werden **nicht** erzeugt.

## Installation

Als Site-User:

```bash
cp orbvis_board_generator.py ~/local/bin/orbvis_board_generator
chmod 755 ~/local/bin/orbvis_board_generator
```

## Aufruf

```bash
# Vorschau ohne Änderung
orbvis_board_generator --hostgroup standort-a --name standort_a --title "Standort A" --dry-run

# Anlegen
export ORBVIS_PASSWORD='...'
orbvis_board_generator --hostgroup standort-a --name standort_a --title "Standort A" --user automation

# Auswahl über ein Host-Label
orbvis_board_generator --label location:site-a --name site_a --user automation
```

Die Anmeldung läuft mit einem Checkmk-Benutzer, der in OrbVis Boards anlegen darf. Ohne
`ORBVIS_PASSWORD` wird das Automation-Secret des Benutzers aus der Site gelesen.

| Option | Bedeutung |
|---|---|
| `--classes datei.json` | eigene Geräteklassen: `[["Titel", "Regex", zusammenfassen], ...]`, Reihenfolge = Priorität |
| `--exclude REGEX` | Hosts mit passendem Namen nicht auf das Board nehmen (mehrfach möglich), z. B. reine Ping-Adressen |
| `--max-block N` | Klassen mit mehr Hosts werden zusammengefasst (Standard 60) |
| `--overwrite` | vorhandenes Board ersetzen |
| `--connection ID` | OrbVis-Verbindung (Standard `live_1`) |

## Zu beachten

- `--overwrite` verwirft alle von Hand vorgenommenen Verschiebungen und Ergänzungen.
- Neue Hosts erscheinen nicht automatisch auf einem bestehenden Board.
- Ein Sammelobjekt enthält die Hosts namentlich, die beim Erzeugen vorhanden waren.
