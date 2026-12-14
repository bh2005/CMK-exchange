# Topologie-Export (draw.io) für Checkmk

Checkmk-2.5-GUI-Seite, die die Netzwerk-Topologie aus den LLDP-Daten des
**NVDCT** als **draw.io-Datei** herunterlädt. Die Datei lässt sich in
[draw.io](https://app.diagrams.net/) (Browser oder Desktop-App) öffnen und weiterbearbeiten.

**Repository:** [bh2005/CMK-exchange](https://github.com/bh2005/CMK-exchange/tree/main/netzwerk/NVDCT-Topologie-drawio)

## Was es tut

* **Ganzer Standort:** Eine Hostgruppe wird zu einer Zeichnung mit allen Switches, ihrem Status und den Verbindungen
  samt Portnamen.
* **Rund um einen Host:** Ein Host plus 1 bis 6 Ebenen Nachbarn (`topology_drawio.py?host=<name>&depth=2&download=1`).
* **Große Standorte** werden auf mehrere draw.io-Seiten verteilt: eine Übersicht, je Bereich eine Seite, am Ende die
  Hosts ohne LLDP-Verbindung. Kästen sind anklickbar (Sprung zum Host in Checkmk bzw. zur Bereichsseite).
* **Baum-Layout:** Kern oder Starthost oben, Unter-Switches darunter, Endgeräte als Block unter ihrem Switch,
  rechtwinklige Linien. Geräte außerhalb des Standorts stehen in einer Reihe oben, Geräte nur mit MAC-Adresse
  werden zu einem Sammelkasten zusammengefasst.
* **Farben:** grün = Host UP, rot = DOWN, blau gestrichelt = Nachbar außerhalb, gelb = Geräte ohne Namen.
* Menü: **Monitor > Overview** und **Setup > Hosts**.

## Voraussetzungen

* Checkmk **2.5** (getestet mit 2.5.0p18, Pro).
* MKP **nvdct** mit regelmäßigem Lauf (liefert `var/check_mk/topology/data/default/data_L2_LLDP.json`).
* HW/SW-Inventur mit LLDP-Daten.
* Berechtigung `general.parent_child_topology`.
* Namenskonvention (siehe unten), damit die Bereichsaufteilung sinnvoll arbeitet.

## Installation

Per MKP: `mkp/topology_drawio-1.0.0.mkp` unter **Setup > Maintenance > Extension packages** hochladen und aktivieren,
oder auf der Konsole als Site-User:

```bash
mkp add topology_drawio-1.0.0.mkp
mkp enable topology_drawio 1.0.0
omd reload apache
```

Manuell: die Dateien aus `cmk25/local/` nach `~/local/` kopieren und `omd reload apache` ausführen.

| Datei | Ziel (relativ zu `~/local/`) |
|---|---|
| `lib/python3/cmk_addons/plugins/topology_drawio/export.py` | gleicher Pfad |
| `share/check_mk/web/plugins/pages/topology_drawio.py` | gleicher Pfad |
| `share/check_mk/web/plugins/wato/topology_drawio_menu.py` | gleicher Pfad |

## Namenskonvention

Die Aufteilung in Bereiche und das Layout stützen sich auf die Hostnamen:

* Netzgeräte beginnen mit `sw-`, `r-`, `rt-`, `fw-`, `wlc-`, `igw-` oder `egw-` (Trennzeichen `-` oder `_`).
* Nach Gerätetyp und optionalem Land/Standort (`sw-de-ber-…`) kommt der Bereich, z. B. `sw-de-ber-lab-east-17`
  gehört zum Bereich `lab`, ab 40 Geräten weiter geteilt nach `east`.
* Kern-Switches erkennt das Skript an `-bb-`, `-core-` oder `-l3core-` im Namen.

Wer ein anderes Schema nutzt, bekommt trotzdem eine Zeichnung, nur die Seitenaufteilung ist dann grober.
Die Muster stehen am Anfang von `export.py` (`NETDEV`, `CORE`, `CORE_HOST`, `COUNTRIES`), dort lassen sie sich anpassen.

## Seitennamen mit Klartext (Kürzelliste)

Der erste Namensteil des Bereichs lässt sich in den Seitennamen übersetzen, z. B. wird `dc-a` zu "Rechenzentrum a".
Die Liste steht in `~/etc/check_mk/topology_drawio_abbrev.json` und wird bei jedem Export gelesen
(kein Neustart nötig). Als Vorlage dient `topology_drawio_abbrev.json.example` in diesem Ordner:

```json
{
  "_hinweis": "Kürzel (klein geschrieben) -> Klartext für die Seitennamen",
  "dc": "Rechenzentrum",
  "wh": "Lager",
  "lab": "Labor"
}
```

* Eintrag ändern, ergänzen oder löschen, Schlüssel klein schreiben.
* Schlüssel mit `_` am Anfang sind Kommentare.
* Fehlt die Datei oder ist sie kein gültiges JSON, werden die Namen nicht übersetzt.
* Die Datei liegt außerhalb von `local/` und bleibt bei Updates des Pakets unverändert.

## Einstellungen im Code

Am Anfang von `export.py`:

| Konstante | Bedeutung | Standard |
|---|---|---|
| `SPLIT_FROM` | ab so vielen Kästen wird auf mehrere Seiten verteilt | 60 |
| `MAX_AREA` | Bereiche mit mehr Switches werden nach dem nächsten Namensteil geteilt | 40 |
| `MAX_BOXES` | Seiten mit mehr Kästen (mit Endgeräten) werden entlang der Verbindungen geteilt | 40 |
| `MIN_AREA` | kleinere Bereiche werden zu "… übrige" zusammengefasst | 4 |
| `MAX_SLOTS`, `LEAF_COLS` | Breite des Baums und Endgeräte je Zeile | 9, 6 |

## Beispiel

`beispiel/Topologie_BER_Beispiel.drawio` ist ein Export mit erfundenen Hosts (Standort "Berlin Campus", 83 Geräte,
vier Bereiche). Die Datei lässt sich in draw.io öffnen, um zu sehen, wie die Seiten aussehen: Übersicht, Kern und
je Bereich eine Seite. Die Links in den Kästen zeigen auf `checkmk.example.com` und führen ins Leere.

## Hinweise

* Der Menüeintrag unter **Monitor > Overview** ergänzt eine interne Funktion von Checkmk (`view_menu_items`) und
  sollte nach einem Checkmk-Update geprüft werden. Schlägt das Ergänzen fehl, bleibt die GUI unberührt
  (Eintrag im GUI-Log); die Seite ist dann weiter über **Setup > Hosts** erreichbar.
* Die Zeichnung zeigt den Stand der letzten NVDCT-Läufe, das Datum steht im Titel jeder Seite.

---

**Lizenz:** GPLv2 · **Autor:** Bernd Holzhauer
