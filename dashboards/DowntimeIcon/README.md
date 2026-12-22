# Eigenes Downtime-Icon für Checkmk

Ersetzt das rote Downtime-Symbol (Kegel) durch eine eigene Datei, zum Beispiel ein blaues Icon. Services und Hosts in Downtime fallen dadurch in Tabellen, Kacheln und Dashboards deutlicher auf.

Beiliegend: `icon_downtime.svg`, das Original-Icon in Blau (`#1E78E6` und `#1459B3`).

Geprüft mit **Checkmk 2.5.0p18 (Pro)** im Quelltext und per HTTP-Abruf (die Datei wird ausgeliefert). Die Darstellung in den Ansichten sollte jeder nach dem Einspielen selbst ansehen.

## Funktionsweise

Checkmk sucht Icons zuerst im lokalen Verzeichnis der Site und erst danach im Installationsverzeichnis. Eine Datei mit dem gleichen Namen im lokalen Verzeichnis ersetzt also das mitgelieferte Icon. Das Original wird nicht verändert und Updates überschreiben die lokale Datei nicht.

Suchreihenfolge (Auszug aus dem Quelltext, `cmk/gui/theme/_theme_type.py`):

1. `themes/<aktives Theme>/images/icon_<name>.svg`, danach `.png`, jeweils zuerst lokal, dann im Standard
2. `themes/facelift/images/icon_<name>.svg` und `.png` (die Basis aller Themes)
3. `images/icons/<name>.png`

SVG hat vor PNG Vorrang.

## Installation

Als `root` auf dem Checkmk-Server (`SITE` durch den Site-Namen ersetzen):

```bash
D=/omd/sites/SITE/local/share/check_mk/web/htdocs/themes/facelift/images
mkdir -p $D
install -o SITE -g SITE -m 644 icon_downtime.svg $D/icon_downtime.svg
chown SITE:SITE /omd/sites/SITE/local/share/check_mk/web/htdocs/themes \
    /omd/sites/SITE/local/share/check_mk/web/htdocs/themes/facelift $D
```

Ein Neustart der Site ist nicht nötig. Im Browser Strg+F5 drücken.

Test: `https://SERVER/SITE/check_mk/themes/facelift/images/icon_downtime.svg` (nach dem Login) zeigt das blaue Icon.

Soll die Änderung nur für ein Theme gelten, legt man die Datei stattdessen unter `themes/modern-dark/images/` bzw. dem Ordner des gewünschten Themes ab.

## Eigenes Icon verwenden

- Dateiname muss `icon_downtime.svg` (oder `icon_downtime.png`) lauten.
- Das Original hat das Seitenverhältnis 320 × 394 (`viewBox="0 0 320 394"`). Ein Icon mit ähnlichem Format wird nicht verzerrt.
- Farben stehen im Original im `<style>`-Block (`.st0`, `.st1`, `.st2`) und lassen sich dort ändern.

## Größer darstellen (optional)

Das Icon bleibt klein, weil Checkmk die Größe vorgibt. Wer es vergrößern will, braucht zusätzlich eine CSS-Regel in einem eigenen Theme, zum Beispiel:

```css
img.icon, img.iconbutton { height: 24px; width: 24px; }
```

Das wirkt auf **alle** Icons, nicht nur auf Downtime. Der Vorschlag stammt aus dem Forum und ist für 2.5 nicht von mir geprüft.

## Einschränkungen

- Das Icon ist nur ein Symbol. Die Kachel selbst wird dadurch nicht blau. Die Kachel-Ansicht setzt ihre Farbe ausschließlich aus dem Status (`sstate0` bis `sstate3`), es gibt keine CSS-Klasse für Downtime.
- Das Icon gilt überall, wo Checkmk das Downtime-Symbol zeigt, also auch für Hosts. Das Symbol "Host in Downtime" im Ordner-Stil (`emblem_downtime.svg`) bleibt unverändert.
- Nach einem größeren Update lohnt ein Blick, ob Checkmk das Icon umbenannt hat.

## Alternative ohne Eingriff in Checkmk

Services in Downtime lassen sich im Dashboard über den Filter **Service in Downtime** trennen: Ein Widget mit „Downtime = nein“ zeigt die normalen Statusfarben, ein zweites mit „Downtime = ja“ trägt eine eigene Überschrift wie „In Wartung“. Zusätzlich lässt sich in einer geklonten View die Spalte „Service in Downtime“ in die Kachel aufnehmen.

## Deinstallation

```bash
rm /omd/sites/SITE/local/share/check_mk/web/htdocs/themes/facelift/images/icon_downtime.svg
```
