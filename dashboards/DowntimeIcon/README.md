# Blaues Downtime-Icon für Checkmk 2.5 (lokales Theme)

Ersetzt das Downtime-Symbol (Kegel) durch ein blaues Icon. Services und Hosts in Downtime fallen dadurch in Tabellen, Kacheln und Dashboards stärker auf.

Umgesetzt als **lokales Theme**: Es lädt das Standard-Theme `modern-dark` und tauscht nur dieses eine Bild per CSS. Alles andere bleibt unverändert. Wer das Theme nicht auswählt, sieht nichts davon.

Geprüft mit **Checkmk 2.5.0p18 (Pro)**, Theme „Dark“. Das blaue Icon erscheint in den Host-Listen.

## Warum nicht einfach die Icon-Datei ersetzen?

In Checkmk 2.4 und älter genügte es, `icon_downtime.svg` unter `local/share/check_mk/web/htdocs/themes/…/images/` abzulegen. **In 2.5 funktioniert das nicht mehr**: Die Icons stecken mit Hash im Dateinamen im mitgelieferten Frontend-Paket (`cmk-frontend-vue/assets/icon_downtime-<hash>.svg`) und werden als `<img class="cmk-icon" src="…">` gezeichnet. Eine lokale Datei mit dem alten Namen wird nie angefragt. Deshalb wird das Bild hier per CSS ersetzt.

## Dateien

```
dark-downtime/
├── theme.json              Name im Auswahlmenü
├── theme.css               lädt modern-dark, ersetzt das Downtime-Bild
└── images/
    └── downtime_blue.svg   das blaue Icon
```

## Installation

Als `root` auf dem Checkmk-Server (`SITE` durch den Site-Namen ersetzen):

```bash
T=/omd/sites/SITE/local/share/check_mk/web/htdocs/themes
mkdir -p $T
cp -r dark-downtime $T/
chown -R SITE:SITE $T
find $T -type d -exec chmod 755 {} \;
find $T -type f -exec chmod 644 {} \;
```

Ein Neustart der Site ist nicht nötig. Test (nach dem Login): `https://SERVER/SITE/check_mk/themes/dark-downtime/theme.css` liefert die CSS-Datei.

## Theme auswählen

Pro Benutzer: **Benutzermenü → Edit profile → Interface theme → „Dark (Downtime blau)“**, speichern, Seite hart neu laden (Strg+F5).

Für alle Benutzer lässt sich das Standard-Theme in den globalen Einstellungen setzen (Setup → General → Global settings → Interface theme).

## Anpassen

- **Anderes Icon:** `images/downtime_blue.svg` ersetzen. Das mitgelieferte ist das Original-Icon (320 × 394) mit anderen Farben (`#1E78E6`, `#1459B3`). Die Farben stehen im `<style>`-Block der Datei.
- **Größer darstellen:** Zur Regel in `theme.css` Maße ergänzen, zum Beispiel `width: 18px; height: 22px;`. Das wirkt nur auf das Downtime-Icon.
- **Helles Theme:** Die erste Zeile in `theme.css` auf `@import url("../facelift/theme.css");` ändern und das Theme umbenennen (`theme.json`, Ordnername).

## Wichtig zu wissen

- Ein lokales Theme **ersetzt** das Basis-Theme vollständig. Deshalb lädt `theme.css` zuerst das Original per `@import`. Ohne diese Zeile wäre die Oberfläche ungestaltet.
- Die Regel erkennt das Bild am Dateinamen `icon_downtime-`. Checkmk kann diesen Namen oder die Icon-Technik in einer späteren Version ändern. Nach einem Update prüfen, ob das blaue Icon noch erscheint.
- Das Icon ersetzt das Downtime-Symbol überall, wo Checkmk es zeigt, bei Hosts und bei Services.
- Services eines Hosts in Downtime bekommen ein anderes Symbol (Ordner mit Emblem). Dieses bleibt unverändert.
- Die Kachel selbst wird nicht blau. Die Kachel-Ansicht setzt ihre Farbe nur aus dem Status (`sstate0` bis `sstate3`), eine Klasse für Downtime gibt es nicht.

## Alternative ohne Theme

Services in Downtime lassen sich im Dashboard über den Filter **Service in Downtime** trennen: Ein Widget mit „Downtime = nein“ zeigt die normalen Statusfarben, ein zweites mit „Downtime = ja“ trägt eine eigene Überschrift wie „In Wartung“. In einer geklonten View lässt sich außerdem die Spalte „Service in Downtime“ in die Kachel aufnehmen.

## Deinstallation

Zuerst im Profil wieder das Theme „Dark“ wählen, dann:

```bash
rm -r /omd/sites/SITE/local/share/check_mk/web/htdocs/themes/dark-downtime
```
