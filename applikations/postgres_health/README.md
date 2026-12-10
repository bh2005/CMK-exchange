# PostgreSQL Health für Checkmk

Ergänzt das mitgelieferte `mk_postgres` um die Prüfungen, die dort fehlen: **Uhrzeit, Wraparound, Replikation,
Replikations-Slots, WAL-Archivierung, hängende Transaktionen und volllaufende Sequenzen.**

![Checkmk](https://img.shields.io/badge/Checkmk-2.5-green) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-12%2B-blue) ![License](https://img.shields.io/badge/license-GPLv2-blue)

## Services

| Service | Prüft | WARN | CRIT |
| --- | --- | --- | --- |
| PostgreSQL *Port* Health | Verbindung, Rolle, Version | Abfrage fehlgeschlagen | keine Verbindung |
| PostgreSQL *Port* Timesync | Uhr der Datenbank gegen die Uhr des messenden Rechners | 10 s | 15 s |
| PostgreSQL *Port* Wraparound | Anteil verbrauchter Transaction-IDs der ältesten Datenbank | 50 % | 70 % |
| PostgreSQL *Port* Replication | Primary: Standbys vorhanden, Rückstand. Standby: empfängt, Rückstand | 60 s / 100 MiB, Rollenwechsel | 5 min / 1 GiB, Standby fehlt oder empfängt nicht |
| PostgreSQL Slot *Port/Name* | Slot aktiv, zurückgehaltenes WAL | inaktiv, 1 GiB | 5 GiB, WAL verloren |
| PostgreSQL *Port* WAL Archive | Archivierung erfolgreich, wartende Dateien | 10 Dateien | letzter Versuch fehlgeschlagen, 50 Dateien |
| PostgreSQL *Port* Transactions | *idle in transaction*, alte und vorbereitete Transaktionen | 5 min / 1 h / 10 min | 30 min / 4 h / 1 h |
| PostgreSQL *Port* Sequences | vollste Sequenz aller Datenbanken | 75 % | 90 % |

Alle Schwellen sind in der GUI änderbar (*Setup → Services → Service monitoring rules → „PostgreSQL Health: …"*).

Replikation, Slots und WAL Archive erscheinen nur, wenn sie auf der Instanz eingerichtet sind. Die bei der
Service-Discovery vorhandenen Standbys merkt sich der Check, damit ein verschwundener auffällt. Nach einem gewollten
Umbau die Discovery neu ausführen (Parameter aktualisieren).

Verbindungen, Sperren, Abfragedauer, Bloat, Datenbankgröße und Vacuum-Zeiten prüfen die in Checkmk eingebauten
Checks. Deren Daten liefert `mk_postgres` oder [der Spezialagent](#eingebaute-postgresql-checks-ohne-agentenplugin).

## Zwei Wege

| | Spezialagent | Agentenplugin |
| --- | --- | --- |
| läuft auf | Checkmk-Server | Datenbankserver |
| Einrichtung | Regel in der GUI, Passwort im Passwortspeicher | Datei auf dem Server |
| braucht | `psql` auf dem Checkmk-Server, Datenbank per Netz erreichbar | Agent und `psql` auf dem Datenbankserver |

### Spezialagent

1. Auf dem Checkmk-Server `psql` installieren (Debian: `apt install postgresql-client`) und die Dateien kopieren:

```bash
# als Site-Benutzer
cp -r cmk25/local/lib/python3/cmk_addons ~/local/lib/python3/
install -D -m 755 agent/postgres_health.py ~/local/share/check_mk/agents/plugins/postgres_health
omd restart automation-helper && cmk -R && omd reload apache
```

2. In *Setup → Passwords* das Datenbankpasswort anlegen.
3. Regel *PostgreSQL Health* für den Datenbank-Host anlegen: Benutzer, Passwort aus dem Speicher.
4. Hat der Host auch einen Checkmk-Agent: in den Host-Eigenschaften *Configured API integrations and Checkmk agent* wählen.
5. Service-Discovery ausführen.

## Installation als Agentenplugin

### 1. Auf dem Datenbankserver (als root)

Voraussetzung: Linux, Checkmk-Agent, Python 3 (≥ 3.6) und `psql`.

```bash
install -m 755 agent/postgres_health.py /usr/lib/check_mk_agent/plugins/postgres_health
```

Ohne Konfiguration verbindet sich das Plugin als Betriebssystem-Benutzer `postgres` mit Port 5432. Für andere Fälle
`agent/postgres_health.cfg.example` nach `/etc/check_mk/postgres_health.cfg` kopieren und anpassen.

Testlauf:

```bash
/usr/lib/check_mk_agent/plugins/postgres_health
```

### 2. Auf dem Checkmk-Server (als Site-Benutzer)

```bash
cp -r cmk25/local/lib/python3/cmk_addons ~/local/lib/python3/
omd restart automation-helper
cmk -R
omd reload apache
```

Danach beim Host die Service-Discovery ausführen.

## Eigener Datenbankbenutzer

Statt des Superusers `postgres` genügt:

```sql
CREATE USER monitoring PASSWORD '...';
GRANT pg_monitor TO monitoring;
GRANT pg_read_all_data TO monitoring;   -- nur für Sequences, ab PostgreSQL 14
```

Ohne Leserecht meldet der Service Sequences „Keine Leserechte auf N Sequenz(en)". Vor PostgreSQL 14 hilft
`GRANT SELECT ON ALL SEQUENCES IN SCHEMA ... TO monitoring;`. Wer das Recht nicht vergeben will, schaltet die
Prüfung ab (`sequences = no` bzw. in der Regel).

Das Passwort gehört in die `~/.pgpass` des `os_user`, nicht in die Konfigurationsdatei des Plugins.

## Datenbank auf einem anderen Host oder in einem Container

```ini
[postgres]
host = db.example.com
db_user = monitoring
```

```ini
[postgres]
os_user =
psql = docker exec -i my-postgres psql
db_user = postgres
```

## Eingebaute PostgreSQL-Checks ohne Agentenplugin

In der Regel des Spezialagenten die Option **Daten fuer die eingebauten PostgreSQL-Checks liefern** einschalten. Der Agent liefert dann dieselben Sektionen wie `mk_postgres` (Locks, Sessions, Verbindungen, Datenbank-Statistik und -Größe, Abfragedauer, VACUUM/ANALYZE, Verbindungszeit, Bloat), und die mitgelieferten Checks samt ihren Regeln laufen ohne Installation auf dem Datenbankserver.

- Nicht enthalten: *PostgreSQL Instance* und *Process Count*, beide brauchen die Prozessliste des Servers.
- Nicht gleichzeitig `mk_postgres` auf demselben Host installieren, sonst kommen die Sektionen doppelt.
- Die Bloat-Abfrage ist bei großen Datenbanken aufwendig und lässt sich abschalten.

## Stand

Die Zusatzprüfungen sind gegen PostgreSQL 17 mit Primary und Standby (Docker) getestet. Der Spezialagent, auch mit
den Daten für die eingebauten Checks, läuft auf Checkmk 2.5.0p18 gegen PostgreSQL 13. Das Agentenplugin ist auf
einem Datenbankserver noch nicht im Einsatz erprobt.
