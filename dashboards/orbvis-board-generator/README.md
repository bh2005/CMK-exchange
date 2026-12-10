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
cp orbvis_publish.py ~/local/bin/          # wird von beiden Skripten gebraucht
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
| `--keep-positions` | vorhandenes Board fortschreiben, siehe „Anordnung behalten“ |
| `--overwrite` | vorhandenes Board ersetzen |
| `--connection ID` | OrbVis-Verbindung (Standard `live_1`) |

## Anordnung behalten (`--keep-positions`)

Gilt für beide Skripte. Beim erneuten Erzeugen

- bleiben vorhandene Hosts, Überschriften und Sammelobjekte an ihrem Platz,
- bleiben selbst hinzugefügte Objekte und von Hand gesetzte Linienknicke erhalten,
- werden neue Hosts unten unter „Neu hinzugekommen“ abgelegt,
- entfallen Hosts, die nicht mehr zur Auswahl gehören (sie werden aufgelistet).

Mit `--dry-run --keep-positions` sieht man vorab, was sich ändern würde. Vor jedem
Ersetzen wird das bisherige Board nach `var/orbvis/board_backups/` gesichert.

## Zu beachten

- `--overwrite` verwirft alle von Hand vorgenommenen Verschiebungen und Ergänzungen.
- Neue Hosts erscheinen nicht automatisch auf einem bestehenden Board.
- Ein Sammelobjekt enthält die Hosts namentlich, die beim Erzeugen vorhanden waren.

---

# Automap aus LLDP/CDP (`orbvis_automap.py`)

Baut ein Board aus den Nachbarschaften im Checkmk-HW/SW-Inventar: Startpunkt wählen,
Tiefe wählen, fertig.

```bash
cp orbvis_automap.py ~/local/bin/orbvis_automap && chmod 755 ~/local/bin/orbvis_automap

orbvis_automap --start sw-core-01 --depth 2 --dry-run
orbvis_automap --start sw-core-01 --depth 2 --name map_core --user automation
```

| Option | Bedeutung |
|---|---|
| `--start HOST` | Startpunkt (Hostname in Checkmk), mehrfach möglich; alle stehen in der obersten Ebene |
| `--depth N` | Anzahl der Sprünge vom Startpunkt |
| `--exclude REGEX` | Hosts weder anzeigen noch durchlaufen |
| `--with-aps` / `--ap-regex` | Access Points mit aufnehmen (standardmäßig ausgeblendet) |
| `--traffic-label` | Beschriftung der Linien: `bandwidth` (Standard), `percent`, `both`, `none` |
| `--no-traffic` | Linien ohne Zustand und Auslastung |
| `--tree-only` | nur den Weg vom Startpunkt, keine Querverbindungen |
| `--max-nodes N` | Obergrenze (Standard 150) |
| `--per-row N` | Symbole je Zeile (Standard 12) |
| `--min-width` / `--min-height` | Mindestgröße der Fläche (Standard 1920 × 1080); die Symbole verteilen sich darauf |
| `--keep-positions` | vorhandenes Board fortschreiben, siehe „Anordnung behalten“ |
| `--overwrite` | vorhandenes Board ersetzen |

Voraussetzung: LLDP- oder CDP-Daten im Inventar (`inv_lldp_cache`, `inv_cdp_cache` oder
vergleichbare Plugins, Knoten `networking.lldp_cache` / `networking.cdp_cache`).

Nachbarn werden über Hostnamen (ohne Domain), den selbst gemeldeten Gerätenamen und die
IP-Adresse zugeordnet. Nicht zuordenbare Nachbarn listet das Skript auf. Die Linien haften
an den Symbolen. Findet sich zum lokalen Port ein Interface-Service mit Durchsatzwerten
(über die Inventar-Tabelle `networking.interfaces`), zeigt die Linie dessen Zustand,
Auslastungsfarbe und Werte. Linien ohne passenden Service bleiben neutral.

