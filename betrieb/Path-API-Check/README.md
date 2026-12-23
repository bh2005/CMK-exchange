# Path API Check (mit Zertifikatsprüfung)

Überwacht Werte aus HTTP-JSON-APIs: Ein Special Agent holt einen oder mehrere Endpunkte, eine Regel in der GUI legt
fest, welche JSON-Felder als Dienst, Metrik oder Zustand bewertet werden (String-Regex, Zustandszuordnung, Integer,
Float, Anzahl Listenelemente, Umrechnung, Schwellen nach oben und unten).

![Checkmk](https://img.shields.io/badge/Checkmk-2.4%20%2F%202.5-green) ![Typ](https://img.shields.io/badge/Typ-Special%20Agent%20%2B%20Check-blue)

## Herkunft

Das Paket stammt von **Frank Baier (SWR)**, zu finden im GitLab der ARD:
<https://gitlab.ard.de/checkmk/swr/path_api_check> (Stand: Commit `1f01685`, 22.07.2026). Vielen Dank an Frank für die
Arbeit. Alles Wesentliche (Agent, Check, Regelsätze, Dokumentation) ist sein Werk, die Anleitung in
[README-original-SWR.md](README-original-SWR.md) ist seine unveränderte README.

> **Lizenz:** Im Original ist keine Lizenz hinterlegt (kein LICENSE-Datei, nur der Kopf `(c) 2026 SWR`). 

## Was in dieser Fassung anders ist

Vier Änderungen, siehe [cert-fix.patch](cert-fix.patch):

| | Original | Hier |
| --- | --- | --- |
| TLS-Zertifikat des Endpunkts | wird **nie** geprüft (`--no-cert-validation` hatte `default=True` und wurde vom Regelsatz nicht gesteuert) | wird geprüft |
| Abschalten | nicht möglich | Regelfeld *Disable TLS certificate validation* (nur für Tests) |
| Strenge X.509-Prüfung von Python 3.13 | nicht relevant, weil nichts geprüft wurde | Regelfeld *Tolerate missing keyCertSign in intermediate CA* (`--lenient-x509`), Standard aus |
| HTTP-Statuscode | wird nicht bewertet: ein 503 mit JSON-Body `{"status":"ok"}` bleibt OK | Check-Regel *State for HTTP status codes 400 and above* (CRIT / WARN / ignorieren), ohne die Option CRIT |
| Fehlermeldung bei Verbindungsfehlern | ganze Python-Ausnahme (mehrere Zeilen, Objektadresse) | eine kurze Zeile, z. B. `10.0.0.5:443: Connection refused` oder `…: connection timed out (10 s)` |

Hintergrund: Im Original ist das Verhalten fest eingebaut, die README nennt es "disabled by default". Das heißt, Bearer
Token und Basic-Anmeldedaten gehen über ungeprüfte Verbindungen, und ein Angreifer im Netz könnte sie mitlesen.
Alte Regeln ohne das neue Feld bekommen die Prüfung automatisch.

`--lenient-x509` lässt Vertrauensanker, Kette, Gültigkeit und Hostnamen weiter prüfen und schaltet nur
`VERIFY_X509_STRICT` ab. Das ist nötig, wenn eine Zwischen-CA `pathlen` hat, aber kein `keyCertSign` (Fehler
`Path length given without key usage keyCertSign`), wie bei der internen "KS Linux CA". Die bessere Lösung ist, die CA
korrekt neu auszustellen.

Beim Statuscode wird bei einem Fehlercode (4xx/5xx) nur diese Meldung ausgegeben, der Body wird dann nicht mehr
ausgewertet. Mit *Ignore the status code* verhält sich der Check wie im Original. Alte Regeln ohne die Option bekommen
CRIT, das ist eine Verhaltensänderung gegenüber dem Original.

Geänderte Dateien: `special_agents/agent_path_check.py` (Default, SSL-Kontext, kurze Fehlertexte),
`agent_based/jsonpath_check.py` (Statuscode), `rulesets/datasource_path_check.py` (zwei neue Felder),
`rulesets/ruleset_jsonpath_check.py` (Statuscode-Option), `server_side_calls/special_agent.py` (Felder weitergeben).

## Installation

Dateien nach `local/lib/python3/cmk_addons/plugins/path_api_check/` der Site kopieren
([cmk25/](cmk25/local/lib/python3/cmk_addons/plugins/path_api_check/)), `libexec/agent_path_check` ausführbar
machen, danach `omd restart automation-helper` und `cmk -O`. Ein MKP gibt es in dieser Fassung noch nicht.

## Stolpersteine

- **Vertrauensspeicher:** Die Prüfung nutzt die *Trusted certificate authorities* der Site (`REQUESTS_CA_BUNDLE`).
  Endpunkte mit Zertifikaten einer internen CA brauchen deren Root-Zertifikat dort.
- **Strenge Prüfung in Python 3.13:** Zwischen-CAs mit `pathlen`, aber ohne `keyCertSign`, werden abgelehnt (siehe oben).
  Mit `--lenient-x509` funktioniert es. Ein selbstsigniertes Zertifikat oder ein falscher Hostname werden dadurch nicht
  akzeptiert.
- **Proxy:** Der Agent läuft auf der Site und folgt deren `http_proxy`/`https_proxy`. Die Python-Bibliothek `requests`
  wertet Einträge wie `*.beispiel.net` in `NO_PROXY` nicht aus (das Sternchen wird nicht aufgelöst). Hostnamen können
  deshalb trotz `NO_PROXY` über den Proxy laufen und dort mit "403 Access Denied" enden. IP-Adressen und CIDR-Bereiche
  funktionieren.
- **Anmeldedaten:** Immer über den Passwortspeicher eintragen. Die Kommandozeilenoptionen `--password` und `--token`
  stehen im Klartext in der Prozessliste.
- **Regelsatz-Migration:** `_migrate_path_check_params` setzt `auth_type` bei jedem Aufruf auf "keine". Ob die GUI
  dadurch beim Öffnen einer gespeicherten Regel die Anmeldung zurücksetzt, ist nicht geprüft.
- **Antwort im Klartext:** Der gesamte Antworttext des Endpunkts landet im Agentenausgang der Site. Endpunkte mit
  vertraulichen Feldern entsprechend behandeln.

## Getestet

Checkmk 2.5.0p18 (Pro), Site `test` (Python 3.13.14): selbstsigniertes Zertifikat wird ohne das Feld abgelehnt, mit
*Disable TLS certificate validation* akzeptiert und mit `--lenient-x509` weiter abgelehnt. Endpunkte der internen CA
scheitern ohne `--lenient-x509` an `keyCertSign` und liefern mit dem Schalter HTTP 200. Ein Endpunkt ohne passende
IP im Zertifikat scheitert korrekt mit "IP address mismatch". Regelsatz lädt, Argumentaufbau stimmt.

Mit einer echten Regel (Health-Endpunkt von Strippenwerk) läuft der Dienst auf test. Fehlerfälle gegen den echten Agent
geprüft: Status `degraded` (CRIT), HTTP 503 und 404 (CRIT, WARN oder ignoriert je nach Option), Port geschlossen,
Verbindung verweigert, Host nicht erreichbar, TLS-Fehler, Proxy-Fehler, leere Antwort, Dienst ohne Regel (UNKNOWN).
Noch nicht getestet: GUI-Darstellung der neuen Felder, Regel mit Authentifizierung, Ausfall des Special Agents selbst.


