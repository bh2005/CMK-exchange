# Changelog – Parent-Sync (LLDP)

Checkmk-2.5-Erweiterung, neueste Version zuerst. Paketname: `parent_sync`

## 1.0.0 – 2026-12-18 (Checkmk 2.5.0 oder neuer)

Erste öffentliche Version.

- Parents für Switches, Firewalls und Access Points aus den NVDCT-Daten (LLDP/CDP) ableiten und per REST-API setzen.
- Wurzeln je Insel: Core-Switches (`core_regex`), sonst der Switch mit den meisten Nachbarn; Breitensuche für die Parents.
- AP-Zuordnung aus bis zu 14 Ständen, damit auch ausgeschaltete APs einen Parent bekommen.
- Änderungen nur an Hosts ohne Parent oder mit selbst gesetztem Parent (`managed.json`); von Hand gesetzte Parents
  bleiben unberührt.
- Obere Ebene (Router, Firewall) über `static.json`.
- Trockenlauf als Standard; `--apply`, `--activate`, `--force`, `--report`.
- Plausibilitätsgrenzen: Alter des Stands, Mindestzahl Knoten, Höchstzahl Änderungen je Lauf.
