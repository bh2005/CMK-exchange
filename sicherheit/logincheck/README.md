# HTTP Login Check für Checkmk

Prüft, ob die **Anmeldung an einer Web-API** noch funktioniert. Ein Special Agent schickt Benutzername und Passwort
per HTTP POST an den Login-Endpunkt und zeigt das Ergebnis in Checkmk als Service **HTTP Login Check**.

Damit fällt auf, was ein reiner Erreichbarkeits-Check nicht sieht: Der Webserver antwortet, aber niemand kann sich
anmelden (Verzeichnisdienst weg, Datenbank gestört, Passwort abgelaufen).

![Checkmk](https://img.shields.io/badge/Checkmk-2.5-green) ![License](https://img.shields.io/badge/license-GPLv2-blue)

## So funktioniert es

Der Agent sendet:

```http
POST <URL>
Content-Type: application/json
Accept: application/json

{"username": "<Benutzer>", "password": "<Passwort>"}
```

| Antwort | Status | Anzeige |
| --- | --- | --- |
| HTTP 200 | OK | `Login erfolgreich (HTTP 200)` |
| jeder andere Statuscode | CRIT | `Login fehlgeschlagen (Code: 401)` |
| keine Antwort, TLS-Fehler, Zeitüberschreitung (60 s) | CRIT | `Login fehlgeschlagen (Code: EXCEPTION)` |

Die ersten 1500 Zeichen der Antwort stehen in den Details des Service.

## Installation

Das Paket `logincheck-1.0.0.mkp` ist für **Checkmk 2.5.0p1 oder neuer**.

```bash
# als Site-Benutzer auf dem Checkmk-Server
mkp add logincheck-1.0.0.mkp
mkp enable logincheck
omd restart automation-helper
omd reload apache
```

## Einrichtung

1. Einen Host anlegen oder auswählen, an dem der Service erscheinen soll.
2. In *Setup* nach der Regel **Login Check (HTTP POST)** suchen und sie für diesen Host anlegen.
3. Service-Discovery auf dem Host ausführen und die Änderungen aktivieren.

| Feld | Pflicht | Bedeutung |
| --- | --- | --- |
| Login endpoint URL | ja | vollständige URL, z. B. `https://api.example.com/login` |
| Username | ja | Benutzer für die Anmeldung |
| Password | ja | Passwort, auch aus dem Checkmk-Passwortspeicher |
| Verify TLS certificates | nein | Standard: an |
| Proxy URL | nein | z. B. `http://proxy.example.com:3128` |

## Testen auf der Kommandozeile

```bash
# als Site-Benutzer
~/local/lib/python3/cmk_addons/plugins/logincheck/libexec/agent_logincheck \
    --url https://api.example.com/login --username monitoring --password 'geheim'
```

Optionen: `--insecure` (TLS-Zertifikat nicht prüfen), `--proxy <URL>`.

Ausgabe:

```
<<<logincheck>>>
STATUS:OK CODE:200 RESPONSE:{...}
```

## Sicherheit

* **Eigenes Konto verwenden**, nur für das Monitoring und mit den kleinstmöglichen Rechten.
* **Die Antwort des Servers ist in Checkmk sichtbar.** Viele Login-Endpunkte liefern bei Erfolg ein Sitzungs-Token.
  Dieses steht dann in den Service-Details und kann von jedem gelesen werden, der den Service sehen darf.
* Das Passwort wird dem Special Agent als Kommandozeilenparameter übergeben und ist während des Laufs in der
  Prozessliste des Checkmk-Servers sichtbar.

## Grenzen

* Die Feldnamen `username` und `password` sind fest, gesendet wird immer JSON. Formular-Logins werden nicht unterstützt.
* Nur HTTP 200 gilt als Erfolg. Weiterleitungen werden verfolgt: Landet eine fehlgeschlagene Anmeldung auf einer
  Seite, die mit 200 antwortet, meldet der Check OK. Vor dem Einsatz einmal mit falschem Passwort testen.
* Ein Service je Host. Für mehrere Logins mehrere Hosts anlegen.

## Dateien

| Pfad | Zweck |
| --- | --- |
| `logincheck-1.0.0.mkp` | fertiges Paket (Checkmk 2.5) |
| `cmk25/libexec/agent_logincheck` | Special Agent |
| `cmk25/agent_based/logincheck.py` | Auswertung |
| `cmk25/rulesets/special_agent.py` | Regel in der GUI |
| `cmk25/server_side_calls/special_agent.py` | Aufruf des Special Agents |
| `agent_based/`, `rulesets/`, `server_side_calls/` | älterer Stand ohne TLS- und Proxy-Einstellung, ohne eigenen Special Agent |
