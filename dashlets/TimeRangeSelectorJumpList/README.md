# Zeitraum-Regler mit Sprungliste für Checkmk-Dashboards

Eine kleine Knopfleiste im Dashboard, die **alle Graphen der Seite gleichzeitig** auf einen Zeitraum setzt:

**4 Std | 24 Std | 3 Tage | 7 Tage | 30 Tage | Standard**

Getestet mit **Checkmk 2.5.0p18 (Pro)**.

Daneben gibt es eine **Sprungliste** (Dropdown), die zu einem Abschnitt des Dashboards scrollt.

Die Variante ohne Sprungliste liegt unter [`../TimeRangeSelector/`](../TimeRangeSelector/). Diese hier ist eigenständig, die andere Datei wird nicht benötigt.

## Sprungliste

- Aufgenommen werden alle Widgets mit einem Titel der Form `Name | Zusatz`, zum Beispiel `Standort A | Eingang` und `Standort A | Ausgang`. Beide erscheinen als ein Eintrag `Standort A`.
- Die Auswahl scrollt zum ersten passenden Widget und umrahmt dessen Titel kurz.
- Unten rechts erscheint dann **▲ nach oben**, um zur Leiste zurückzukehren.
- Gibt es keine passenden Titel, bleibt das Dropdown ausgeblendet.
- Das Widget sollte mindestens so breit sein, dass Knöpfe und Dropdown in eine Zeile passen.

## Funktionsweise

`zeitregler_sprungliste.html` wird als URL-Widget (iframe) in das Dashboard eingebunden. Die Seite liegt auf derselben Site und greift deshalb auf das umgebende Dashboard zu. Dort ruft sie die Checkmk-eigene Funktion `cmk.graphs.change_graph_timerange` auf. Die übrigen Graphen ziehen über die Zeitraum-Synchronisation mit.

- Die Auswahl wird je Dashboard im Browser gespeichert (`localStorage`), also pro Benutzer und Browser.
- Neu geladene Graphen werden automatisch wieder auf die Auswahl gesetzt.
- **Standard** löscht die Auswahl und lädt die Seite neu. Danach gelten wieder die Zeiträume aus den Widget-Einstellungen.

## Installation

Als `root` auf dem Checkmk-Server (`SITE` durch den Site-Namen ersetzen):

```bash
install -o SITE -g SITE -m 644 zeitregler_sprungliste.html \
    /omd/sites/SITE/local/share/check_mk/web/htdocs/zeitregler_sprungliste.html
```

Ein Neustart der Site ist nicht nötig.

## Widget im Dashboard anlegen

1. Dashboard im Bearbeitungsmodus öffnen und ein Widget für eine eigene URL hinzufügen (**Custom URL**).
2. Als URL eintragen:

   ```
   /SITE/check_mk/zeitregler_sprungliste.html?d=DASHBOARDNAME
   ```

   Der Parameter `d` trennt die gespeicherte Auswahl je Dashboard. Ohne ihn teilen sich alle Dashboards eine Auswahl.
3. Den Widget-Titel ausblenden und das Widget als flache Leiste oben platzieren.
4. Dashboard speichern und die Seite neu laden.

## Voraussetzung: Zeitraum-Synchronisation

In den Darstellungsoptionen jedes Graph-Widgets darf bei **Time range synchronization** das Häkchen *„Do not follow timerange changes of other graphs on the current page“* **nicht** gesetzt sein. Graphen mit gesetztem Häkchen folgen dem Regler nicht zuverlässig.

## Zeiträume anpassen

Die Stufen stehen am Anfang des Skripts als Beschriftung und Dauer in Sekunden:

```js
var STUFEN = [["4 Std", 14400], ["24 Std", 86400], ["3 Tage", 259200], ["7 Tage", 604800], ["30 Tage", 2592000]];
```

## Einschränkungen

- Der Regler nutzt **interne JavaScript-Funktionen** von Checkmk, keine offizielle Schnittstelle. Nach einem Update kann er ausfallen und sollte dann geprüft werden.
- Er wirkt nur auf Graphen. Tabellen, Top-Listen, Statuskacheln und Gauges bleiben unverändert.
- Bei vielen Graphen dauert das Umstellen einige Sekunden, weil sie nacheinander nachgeladen werden.
- Er funktioniert nur innerhalb eines Dashboards, nicht beim direkten Aufruf der Seite.

## Fehlersuche

| Anzeige / Verhalten | Ursache und Abhilfe |
| --- | --- |
| `nur im Dashboard nutzbar` | Die Seite wurde direkt aufgerufen. Als URL-Widget einbinden. |
| `Fehler: ...` neben den Knöpfen | Die interne Checkmk-Funktion hat sich geändert oder ist nicht verfügbar. |
| Einzelne Graphen bleiben stehen | Zeitraum-Synchronisation dieser Widgets prüfen (siehe oben). |
| Änderungen an der Datei wirken nicht | Browser-Cache leeren (Strg+F5). |

## Deinstallation

Widget aus dem Dashboard entfernen und die Datei löschen:

```bash
rm /omd/sites/SITE/local/share/check_mk/web/htdocs/zeitregler_sprungliste.html
```
