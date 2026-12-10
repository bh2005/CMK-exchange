#!/usr/bin/env python3
"""Checkmk-Agentenplugin: PostgreSQL-Pruefungen, die mk_postgres nicht liefert.

Uhrzeitabweichung, Transaction-ID-Wraparound, Replikation, Replikations-Slots, WAL-Archivierung, lange Transaktionen, Sequenzen.
Nur Standardbibliothek (Python >= 3.6), Zugriff ueber das Programm psql. PostgreSQL >= 12.

Ausgabe: <<<postgres_health:sep(0)>>>, eine JSON-Zeile je Instanz.
Einstellungen: /etc/check_mk/postgres_health.cfg (siehe postgres_health.cfg.example).
"""
import argparse
import configparser
import json
import os
import shlex
import subprocess
import sys
import time

CONFIG_PATH = "/etc/check_mk/postgres_health.cfg"
DEFAULTS = {
    "os_user": "postgres",
    "db_user": "",
    "host": "",
    "port": "5432",
    "database": "postgres",
    "psql": "psql",
    "sequences": "yes",
    "timeout_s": "20",
}

# Basis-LSN: auf einem Standby gibt es pg_current_wal_lsn() nicht
_LSN = "CASE WHEN pg_is_in_recovery() THEN pg_last_wal_replay_lsn() ELSE pg_current_wal_lsn() END"

SQL_INFO = """SELECT json_build_object(
 'version', current_setting('server_version'),
 'in_recovery', pg_is_in_recovery(),
 'archive_mode', current_setting('archive_mode'),
 'freeze_max_age', current_setting('autovacuum_freeze_max_age')::bigint)"""

SQL_BLOCKS = {
    "wraparound": """SELECT coalesce(json_agg(json_build_object('db', datname, 'age', age(datfrozenxid))), '[]')
 FROM pg_database WHERE datallowconn""",
    "standbys": """SELECT coalesce(json_agg(json_build_object(
 'name', application_name, 'addr', host(client_addr), 'state', state, 'sync', sync_state,
 'lag_bytes', pg_wal_lsn_diff(""" + _LSN + """, replay_lsn),
 'lag_s', extract(epoch FROM replay_lag))), '[]')
 FROM pg_stat_replication WHERE state <> 'backup'""",
    "slots": """SELECT coalesce(json_agg(json_build_object(
 'name', slot_name, 'type', slot_type, 'active', active,
 'wal_status', to_jsonb(s) ->> 'wal_status',
 'retained_bytes', pg_wal_lsn_diff(""" + _LSN + """, restart_lsn))), '[]')
 FROM pg_replication_slots s WHERE NOT coalesce((to_jsonb(s) ->> 'temporary')::boolean, false)""",
    "transactions": """SELECT json_build_object(
 'idle_s', coalesce(max(extract(epoch FROM clock_timestamp() - state_change))
           FILTER (WHERE state LIKE 'idle in transaction%'), 0),
 'xact_s', coalesce(max(extract(epoch FROM clock_timestamp() - xact_start)), 0),
 'prepared', (SELECT count(*) FROM pg_prepared_xacts),
 'prepared_s', (SELECT coalesce(max(extract(epoch FROM clock_timestamp() - prepared)), 0) FROM pg_prepared_xacts))
 FROM pg_stat_activity WHERE pid <> pg_backend_pid() AND backend_type = 'client backend'""",
}

SQL_STANDBY = """SELECT json_build_object(
 'receiver', (SELECT status FROM pg_stat_wal_receiver),
 'lag_bytes', pg_wal_lsn_diff(pg_last_wal_receive_lsn(), pg_last_wal_replay_lsn()),
 'delay_s', CASE WHEN pg_last_wal_receive_lsn() = pg_last_wal_replay_lsn() THEN 0
            ELSE extract(epoch FROM now() - pg_last_xact_replay_timestamp()) END)"""

SQL_ARCHIVER = """SELECT json_build_object(
 'archived', archived_count, 'failed', failed_count,
 'ok_age_s', extract(epoch FROM now() - last_archived_time),
 'fail_age_s', extract(epoch FROM now() - last_failed_time),
 'ready', (SELECT count(*) FROM pg_ls_archive_statusdir() WHERE name LIKE '%.ready'))
 FROM pg_stat_archiver"""

SQL_SEQUENCES = """SELECT coalesce(json_agg(x), '[]') FROM (
 SELECT schemaname || '.' || sequencename AS name,
        round(100 * abs(last_value::numeric - CASE WHEN increment_by > 0 THEN min_value ELSE max_value END)
              / nullif(max_value::numeric - min_value, 0), 2) AS pct
 FROM pg_sequences WHERE last_value IS NOT NULL AND NOT cycle
 ORDER BY pct DESC NULLS LAST LIMIT 5) x"""

# pg_sequence statt pg_class: sonst ruft PostgreSQL die Funktion auch fuer Nicht-Sequenzen auf
SQL_SEQUENCES_UNREADABLE = """SELECT count(*) FROM pg_sequence
 WHERE NOT has_sequence_privilege(seqrelid, 'SELECT,USAGE')"""

SQL_DATABASES = "SELECT json_agg(datname) FROM pg_database WHERE datallowconn AND NOT datistemplate"


class QueryError(Exception):
    pass


class Instance:
    def __init__(self, cfg, port):
        self.cfg = cfg
        self.port = port

    def command(self, database):
        cmd = shlex.split(self.cfg["psql"]) + ["-XAtqw", "-v", "ON_ERROR_STOP=1", "-p", self.port, "-d", database]
        if self.cfg["host"]:
            cmd += ["-h", self.cfg["host"]]
        if self.cfg["db_user"]:
            cmd += ["-U", self.cfg["db_user"]]
        # als root: in den Betriebssystem-Benutzer wechseln (peer-Anmeldung ohne Passwort)
        if self.cfg["os_user"] and getattr(os, "geteuid", lambda: 1)() == 0:
            cmd = ["runuser", "-u", self.cfg["os_user"], "--"] + cmd
        return cmd

    def query(self, sql, database=None):
        try:
            p = subprocess.run(self.command(database or self.cfg["database"]), input=sql.encode(),
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               timeout=float(self.cfg["timeout_s"]), cwd="/")
        except subprocess.TimeoutExpired:
            raise QueryError("Zeitueberschreitung")
        except OSError as e:
            raise QueryError(str(e))
        if p.returncode != 0:
            lines = p.stderr.decode("utf-8", "replace").strip().splitlines()
            raise QueryError(lines[0] if lines else "psql Exitcode %d" % p.returncode)
        out = p.stdout.decode("utf-8", "replace").strip()
        return json.loads(out) if out else None

    def collect(self):
        data = {"instance": self.port, "errors": {}}
        try:
            data.update(self.query(SQL_INFO))
        except (QueryError, ValueError) as e:
            data["connect_error"] = str(e)[:300]
            return data

        # Uhr der Datenbank gegen die Uhr des Rechners, auf dem das Plugin laeuft (Mitte der Abfragedauer)
        try:
            start = time.time()
            db_time = self.query("SELECT extract(epoch FROM clock_timestamp())")
            data["timesync"] = {"offset_s": round(db_time - (start + time.time()) / 2, 3)}
        except (QueryError, ValueError, TypeError) as e:
            data["errors"]["timesync"] = str(e)[:300]

        blocks = dict(SQL_BLOCKS)
        if data["in_recovery"]:
            blocks["standby"] = SQL_STANDBY
        if data["archive_mode"] != "off":
            blocks["archiver"] = SQL_ARCHIVER
        for name, sql in blocks.items():
            try:
                data[name] = self.query(sql)
            except (QueryError, ValueError) as e:
                data["errors"][name] = str(e)[:300]

        if self.cfg["sequences"].strip().lower() in ("yes", "true", "on", "1"):
            try:
                found, unreadable = [], 0
                for db in self.query(SQL_DATABASES) or []:
                    try:
                        found += [dict(s, db=db) for s in self.query(SQL_SEQUENCES, db) or []]
                        unreadable += self.query(SQL_SEQUENCES_UNREADABLE, db) or 0
                    except (QueryError, ValueError) as e:
                        data["errors"]["sequences"] = ("%s: %s" % (db, e))[:300]
                data["sequences"] = sorted(found, key=lambda s: s["pct"] or 0, reverse=True)[:5]
                data["sequences_unreadable"] = unreadable
            except (QueryError, ValueError) as e:
                data["errors"]["sequences"] = str(e)[:300]
        return data


def main():
    ap = argparse.ArgumentParser(description="Checkmk-Agentenplugin PostgreSQL Health")
    ap.add_argument("--config", default=CONFIG_PATH)
    args = ap.parse_args()
    cp = configparser.ConfigParser(defaults=DEFAULTS, interpolation=None, inline_comment_prefixes=("#",))
    cp.read(args.config)
    cfg = cp["postgres"] if cp.has_section("postgres") else cp["DEFAULT"]

    print("<<<postgres_health:sep(0)>>>")
    for port in cfg["port"].replace(",", " ").split():
        print(json.dumps(Instance(cfg, port).collect(), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
