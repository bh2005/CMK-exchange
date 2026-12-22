# Linkseite (Tool-Dashboard) für Checkmk

Ein Dashboard mit Kacheln, die auf interne Werkzeuge zeigen (Checkmk-Sites, Grafana, Wiki, Planung usw.), gruppiert nach Überschriften. Die Kacheln sind einfache HTML-Links, die Seite braucht kein JavaScript.

Getestet mit **Checkmk 2.5.0p18 (Pro)**.

## Funktionsweise

`tools_links.html` ist eine statische Seite. Sie liegt im `htdocs`-Verzeichnis der Site und wird als URL-Widget (iframe) in ein Dashboard mit nur einem Widget eingebunden. Checkmk liefert Dateien aus `local/share/check_mk/web/htdocs/` unter `/SITE/check_mk/<dateiname>` aus, ohne dass die Site neu gestartet werden muss.

Die Seite hat einen transparenten Hintergrund und passt sich dadurch an das helle oder dunkle Theme an. Die Kacheln sind bewusst hell gehalten, damit sie in beiden Themes lesbar sind.

## Installation

### 1. Seite ablegen

Als `root` auf dem Checkmk-Server (`SITE` durch den Site-Namen ersetzen):

```bash
install -o SITE -g SITE -m 644 tools_links.html \
    /omd/sites/SITE/local/share/check_mk/web/htdocs/tools_links.html
```

Die Datei muss für den Site-Benutzer lesbar sein (Modus 644). Mit Modus 600 liefert Checkmk die Seite nicht aus.

Test im Browser: `https://SERVER/SITE/check_mk/tools_links.html` zeigt die Kacheln.

### 2. Dashboard anlegen

Über die GUI:

1. **Customize → Dashboards → Add dashboard** (Typ *Relative grid*), Titel z. B. „Tools und Links“.
2. Im Bearbeitungsmodus ein Widget vom Typ **Custom URL** hinzufügen.
3. URL eintragen: `/SITE/check_mk/tools_links.html`
4. Widget-Titel ausblenden, Widget über die ganze Dashboard-Fläche ziehen, speichern.

Alternativ per Datei (`~/var/check_mk/web/<benutzer>/user_dashboards.mk`) oder per REST-API (`dashboard_relative_grid`). Das Widget sieht dort so aus:

```python
'widgets': {
    'tools-0': {
        'type': 'url',
        'url': '/SITE/check_mk/tools_links.html',
        'title': 'Tools',
        'show_title': False,
        'background': True,
        'position': (1, 1),
        'size': (0, 0),          # 0 = bis zum Rand
        'reload_on_resize': False,
        'single_infos': [],
    }
}
```

Das Dashboard wird mit `'public': True` für alle Benutzer sichtbar, mit `'topic': 'overview'` erscheint es im Menü unter *Monitor → Overview*.

### Vollständiger Dashboard-Eintrag

So sieht der gesamte Eintrag in `user_dashboards.mk` aus. Die meisten Felder sind Standardwerte, die Checkmk beim Anlegen in der GUI selbst setzt (auch `mtime`). Von Hand ändert man die Datei besser nicht, die GUI ist der einfachere Weg.

```python
'tools': {
    'name': 'tools',
    'title': 'Tools und Links',
    'description': 'Linkseite zu den internen Werkzeugen',
    'owner': 'cmkadmin',
    'topic': 'overview',
    'sort_index': 10,
    'public': True,
    'hidden': False,
    'hidebutton': False,
    'show_title': True,
    'add_context_to_title': False,
    'icon': None,
    'is_show_more': False,
    'packaged': False,
    'public_token_id': None,
    'layout': {'type': 'relative_grid'},
    'context': {},
    'single_infos': [],
    'mandatory_context_filters': [],
    'embedded_views': {},
    'link_from': {},
    'main_menu_search_terms': [],
    'widgets': {
        'tools-0': {
            'type': 'url',
            'url': '/SITE/check_mk/tools_links.html',
            'title': 'Tools',
            'show_title': False,
            'background': True,
            'position': (1, 1),
            'size': (0, 0),
            'reload_on_resize': False,
            'single_infos': [],
        },
    },
},
```

## Links ändern

Die Seite ist in drei Bausteine aufgeteilt:

```html
<h2>Gruppenüberschrift</h2>
<div class="grid">
  <a href="https://host.example.com/" target="_blank" rel="noopener"><b>Name</b><span>Kurzbeschreibung</span></a>
</div>
```

- Neue Kachel: eine `<a>`-Zeile in die passende Gruppe kopieren.
- Neue Gruppe: `<h2>` und `<div class="grid">` kopieren.
- Sonderzeichen in Texten maskieren: `&` als `&amp;`, `<` als `&lt;`.
- `target="_blank"` öffnet den Link in einem neuen Tab. Das ist nötig, weil viele Zielseiten nicht in einem iframe laufen.
- Nach einer Änderung Browser-Cache leeren (Strg+F5).

Die Akzentfarbe (`#2bb39a` Überschriften, `#00594f` Kachelrand) steht am Anfang der Datei im Style-Block.

## Fehlersuche

| Verhalten | Ursache und Abhilfe |
| --- | --- |
| Widget bleibt leer oder zeigt 404 | Datei fehlt oder liegt im falschen Ordner. Pfad und Site-Name in der URL prüfen. |
| Widget zeigt 403 oder bleibt leer, Direktaufruf klappt nicht | Dateirechte: `chmod 644` und Besitzer ist der Site-Benutzer. |
| Änderung nicht sichtbar | Browser-Cache leeren (Strg+F5). |
| Kachel öffnet nichts | Link blockiert den iframe. `target="_blank"` setzen. |

## Deinstallation

Dashboard in der GUI löschen und die Datei entfernen:

```bash
rm /omd/sites/SITE/local/share/check_mk/web/htdocs/tools_links.html
```
