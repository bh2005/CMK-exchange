# CVE-Scanner als Checkmk-Service (CMK 2.5)

## Services

| Service | Host | Inhalt |
|---|---|---|
| **CVE Scan** | jeder gescannte Host (Piggyback) | KEV, Critical, High, unvollständige Prüfung, Alter des Scans |
| **CVE Scanner Run** | Host, auf dem der Scanner läuft | Alter des Laufs, Anzahl Hosts, Fehler je Quelle |

Standardschwellen: KEV = CRIT, Critical 1/5, High 10/50, Scan-Alter 36/54 Stunden.
Konnten Pakete nicht geprüft werden (API-Ausfall), ist der Service **UNKNOWN** statt OK.
Hosts ohne Paketliste (z. B. Switches) erhalten keinen Service.

## Installation

1. Plugin als Site-User kopieren:
   ```bash
   cp -r plugin/cmk_addons ~/local/lib/python3/
   omd restart automation-helper && cmk -R && omd restart apache
   ```
2. Dem Scanner-User Schreibrecht für die Spool-Datei geben (der Agent muss auf dem Server installiert sein):
   ```bash
   sudo touch /var/lib/check_mk_agent/spool/cve_scanner
   ```
   Der Scanner ersetzt die Datei atomar und braucht dafür Schreibrecht auf das Verzeichnis (z. B. per ACL):
   ```bash
   sudo setfacl -m u:SCANNER_USER:rwx /var/lib/check_mk_agent/spool
   ```
3. Scanner mit Spool-Ausgabe starten:
   ```bash
   python3 checkmk_cve_scanner.py --config /etc/cve_scanner/scanner.conf \
       --piggyback-file /var/lib/check_mk_agent/spool/cve_scanner
   ```
   Alternativ in `scanner.conf` unter `[output]`: `piggyback_file = ...`
4. Service Discovery auf dem Scanner-Host und den gescannten Hosts ausführen.

## Andere Quellen

Das Check-Plugin kann auch Ergebnisse anderer Werkzeuge anzeigen, wenn sie dieselben
Sektionen liefern: `cve_scanner_run` (mindestens `scan_ts`) und je Host per Piggyback
`cve_scanner` (`scan_ts`, `packages`, `failed`, `critical`, `high`, `medium`, `low`,
`unrated`, `kev`, `top`). `"kev": null` bedeutet „nicht geprüft“ und ergibt UNKNOWN.
Je Host sollte nur **eine** Quelle liefern.

## Zu beachten

- Der Dateiname der Spool-Datei darf nicht mit einer Ziffer beginnen, sonst verwirft der Agent veraltete Daten, statt dass der Check das Alter meldet.
- Ein Lauf mit `--hosts` ersetzt die Datei durch die Teilmenge. Für Teilläufe eine andere Datei verwenden oder die Option weglassen.
- Bei verteilten Sites muss der Piggyback-Transport zu den anderen Sites eingerichtet sein.
- OSV führt Debian-Pakete unter dem **Quellpaket**-Namen. Das Checkmk-Inventory liefert Binärpaket-Namen, daher können Funde fehlen.
- CVSS-4-Vektoren werden nicht berechnet; solche Funde zählen als „Ohne Bewertung“.
