#!/usr/bin/env python3
"""PostgreSQL Health: Pruefungen, die mk_postgres nicht liefert.

Agentensektion <<<postgres_health:sep(0)>>>, eine JSON-Zeile je Instanz (Item = Port).
"""
import json
from collections.abc import Mapping
from typing import Any

from cmk.agent_based.v2 import (
    AgentSection,
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    Metric,
    Result,
    Service,
    State,
    StringTable,
    check_levels,
    render,
)

Section = Mapping[str, Any]

WRAP_LIMIT = 2**31  # ab hier verweigert PostgreSQL neue Transaktionen (kurz vorher)


def parse_postgres_health(string_table: StringTable) -> Section:
    section = {}
    for line in string_table:
        try:
            data = json.loads(" ".join(line))
            section[str(data["instance"])] = data
        except (ValueError, KeyError, TypeError):
            continue
    return section


agent_section_postgres_health = AgentSection(name="postgres_health", parse_function=parse_postgres_health)


def _discover(section: Section, key: str) -> DiscoveryResult:
    for item, data in section.items():
        if key in data:
            yield Service(item=item)


def _block(item: str, section: Section, key: str):
    """Liefert (Daten, None) oder (None, Result mit der Begruendung)."""
    data = section.get(item)
    if data is None:
        return None, Result(state=State.UNKNOWN, summary="Keine Daten fuer diese Instanz")
    if "connect_error" in data:
        return None, Result(state=State.UNKNOWN, summary="Keine Verbindung, siehe Service Health")
    if key in data.get("errors", {}) and key not in data:
        return None, Result(state=State.UNKNOWN, summary=f"Abfrage fehlgeschlagen: {data['errors'][key]}")
    if key not in data:
        return None, Result(state=State.UNKNOWN, summary="Der Agent liefert dazu keine Daten mehr")
    return data, None


def _count(v: float) -> str:
    return f"{int(v)}"


def _percent(v: float) -> str:
    return f"{v:.1f} %"


# ---- Verbindung ------------------------------------------------------------------------------

def discover_health(section: Section) -> DiscoveryResult:
    for item in section:
        yield Service(item=item)


def check_health(item: str, section: Section) -> CheckResult:
    data = section.get(item)
    if data is None:
        yield Result(state=State.UNKNOWN, summary="Keine Daten fuer diese Instanz")
        return
    if "connect_error" in data:
        yield Result(state=State.CRIT, summary=f"Keine Verbindung: {data['connect_error']}")
        return
    role = "Standby" if data.get("in_recovery") else "Primary"
    yield Result(state=State.OK, summary=f"{role}, Version {data.get('version', '?')}")
    for name, error in data.get("errors", {}).items():
        yield Result(state=State.WARN, summary=f"Abfrage {name} fehlgeschlagen", details=f"{name}: {error}")


check_plugin_postgres_health = CheckPlugin(
    name="postgres_health",
    service_name="PostgreSQL %s Health",
    discovery_function=discover_health,
    check_function=check_health,
)


# ---- Uhrzeit ---------------------------------------------------------------------------------

def discover_timesync(section: Section) -> DiscoveryResult:
    yield from _discover(section, "timesync")


def check_timesync(item: str, params: Mapping[str, Any], section: Section) -> CheckResult:
    data, problem = _block(item, section, "timesync")
    if problem:
        yield problem
        return
    offset = float(data["timesync"]["offset_s"])
    yield from check_levels(abs(offset), levels_upper=params.get("offset_s"), metric_name="pg_time_offset_seconds",
                            render_func=lambda v: f"{v:.1f} s", label="Abweichung der Datenbank-Uhr")
    if abs(offset) >= 1:
        yield Result(state=State.OK, summary="Datenbank geht " + ("vor" if offset > 0 else "nach"))


check_plugin_postgres_health_timesync = CheckPlugin(
    name="postgres_health_timesync",
    sections=["postgres_health"],
    service_name="PostgreSQL %s Timesync",
    discovery_function=discover_timesync,
    check_function=check_timesync,
    check_ruleset_name="postgres_health_timesync",
    check_default_parameters={"offset_s": ("fixed", (10.0, 15.0))},
)


# ---- Transaction-ID-Wraparound ---------------------------------------------------------------

def discover_wraparound(section: Section) -> DiscoveryResult:
    yield from _discover(section, "wraparound")


def check_wraparound(item: str, params: Mapping[str, Any], section: Section) -> CheckResult:
    data, problem = _block(item, section, "wraparound")
    if problem:
        yield problem
        return
    dbs = sorted(data["wraparound"] or [], key=lambda d: d["age"], reverse=True)
    if not dbs:
        yield Result(state=State.UNKNOWN, summary="Keine Datenbank gefunden")
        return
    worst = dbs[0]
    yield from check_levels(
        100.0 * worst["age"] / WRAP_LIMIT,
        levels_upper=params.get("percent"),
        metric_name="pg_wraparound_percent",
        render_func=_percent,
        label=f"Bis zum Wraparound verbraucht ({worst['db']})",
    )
    yield Result(
        state=State.OK,
        notice="\n".join(f"{d['db']}: Alter {d['age']:,} Transaktionen".replace(",", ".") for d in dbs),
    )


check_plugin_postgres_health_wraparound = CheckPlugin(
    name="postgres_health_wraparound",
    sections=["postgres_health"],
    service_name="PostgreSQL %s Wraparound",
    discovery_function=discover_wraparound,
    check_function=check_wraparound,
    check_ruleset_name="postgres_health_wraparound",
    # autovacuum_freeze_max_age (200 Mio.) entspricht gut 9 %: ab 50 % kommt Autovacuum nicht hinterher
    check_default_parameters={"percent": ("fixed", (50.0, 70.0))},
)


# ---- Replikation -----------------------------------------------------------------------------

def _standby_name(s: Mapping[str, Any]) -> str:
    return f"{s.get('name') or '?'}@{s.get('addr') or 'lokal'}"


def discover_replication(section: Section) -> DiscoveryResult:
    for item, data in section.items():
        names = sorted(_standby_name(s) for s in data.get("standbys") or [])
        if names or data.get("in_recovery"):
            # beim Primary werden die vorhandenen Standbys gemerkt, damit ein fehlender auffaellt
            yield Service(item=item, parameters={"expected": names, "was_standby": bool(data.get("in_recovery"))})


def check_replication(item: str, params: Mapping[str, Any], section: Section) -> CheckResult:
    data, problem = _block(item, section, "standbys")
    if problem:
        yield problem
        return
    standbys = data["standbys"] or []
    in_recovery = bool(data.get("in_recovery"))

    if "was_standby" in params and params["was_standby"] != in_recovery:
        yield Result(
            state=State(params.get("role_change_state", 1)),
            summary="Rolle geaendert: jetzt " + ("Standby" if in_recovery else "Primary"),
        )

    if in_recovery:
        info = data.get("standby")
        if not info:
            yield Result(state=State.UNKNOWN, summary="Keine Daten zum Standby")
            return
        if info.get("receiver") == "streaming":
            yield Result(state=State.OK, summary="Standby empfaengt vom Primary")
        else:
            yield Result(state=State.CRIT, summary=f"Standby empfaengt nicht (Status: {info.get('receiver') or 'kein Empfaenger'})")
        if info.get("delay_s") is not None:
            yield from check_levels(float(info["delay_s"]), levels_upper=params.get("lag_s"),
                                    metric_name="pg_replication_lag_seconds", render_func=render.timespan,
                                    label="Rueckstand")
        if info.get("lag_bytes") is not None:
            yield from check_levels(float(info["lag_bytes"]), levels_upper=params.get("lag_bytes"),
                                    metric_name="pg_replication_lag_bytes", render_func=render.bytes,
                                    label="Noch nicht eingespielt")

    present = {_standby_name(s) for s in standbys}
    missing = [n for n in params.get("expected", []) if n not in present]
    if missing:
        yield Result(state=State(params.get("missing_state", 2)), summary=f"Standby fehlt: {', '.join(missing)}")
    if not in_recovery:
        yield Result(state=State.OK, summary=f"{len(standbys)} Standby(s) verbunden")

    for s in standbys:
        name = _standby_name(s)
        if s.get("state") != "streaming":
            yield Result(state=State.WARN, summary=f"{name}: Status {s.get('state')}")
        if s.get("lag_bytes") is not None:
            yield from check_levels(float(s["lag_bytes"]), levels_upper=params.get("lag_bytes"),
                                    render_func=render.bytes, label=f"{name} Rueckstand", notice_only=True)
        if s.get("lag_s") is not None:
            yield from check_levels(float(s["lag_s"]), levels_upper=params.get("lag_s"),
                                    render_func=render.timespan, label=f"{name} Verzoegerung", notice_only=True)
        yield Result(state=State.OK, notice=f"{name}: {s.get('state')}, {s.get('sync')}")

    if not in_recovery and standbys:
        yield Metric("pg_replication_lag_bytes", max(float(s.get("lag_bytes") or 0) for s in standbys))
        yield Metric("pg_replication_lag_seconds", max(float(s.get("lag_s") or 0) for s in standbys))


check_plugin_postgres_health_replication = CheckPlugin(
    name="postgres_health_replication",
    sections=["postgres_health"],
    service_name="PostgreSQL %s Replication",
    discovery_function=discover_replication,
    check_function=check_replication,
    check_ruleset_name="postgres_health_replication",
    check_default_parameters={
        "lag_s": ("fixed", (60.0, 300.0)),
        "lag_bytes": ("fixed", (100 * 1024**2, 1024**3)),
        "missing_state": 2,
        "role_change_state": 1,
    },
)


# ---- Replikations-Slots ----------------------------------------------------------------------

def discover_slot(section: Section) -> DiscoveryResult:
    for item, data in section.items():
        for slot in data.get("slots") or []:
            yield Service(item=f"{item}/{slot['name']}")


def check_slot(item: str, params: Mapping[str, Any], section: Section) -> CheckResult:
    instance, _, name = item.partition("/")
    data, problem = _block(instance, section, "slots")
    if problem:
        yield problem
        return
    slot = next((s for s in data["slots"] or [] if s["name"] == name), None)
    if slot is None:
        yield Result(state=State.CRIT, summary="Slot existiert nicht mehr")
        return
    if slot.get("active"):
        yield Result(state=State.OK, summary=f"aktiv ({slot.get('type')})")
    else:
        yield Result(state=State(params.get("inactive_state", 1)),
                     summary=f"inaktiv ({slot.get('type')}), der Server haelt WAL dafuer zurueck")
    if slot.get("wal_status") in ("unreserved", "lost"):
        yield Result(state=State.CRIT, summary=f"WAL-Status {slot['wal_status']}")
    if slot.get("retained_bytes") is not None:
        yield from check_levels(float(slot["retained_bytes"]), levels_upper=params.get("retained_bytes"),
                                metric_name="pg_slot_retained_bytes", render_func=render.bytes,
                                label="Zurueckgehaltenes WAL")


check_plugin_postgres_health_slot = CheckPlugin(
    name="postgres_health_slot",
    sections=["postgres_health"],
    service_name="PostgreSQL Slot %s",
    discovery_function=discover_slot,
    check_function=check_slot,
    check_ruleset_name="postgres_health_slot",
    check_default_parameters={"retained_bytes": ("fixed", (1024**3, 5 * 1024**3)), "inactive_state": 1},
)


# ---- WAL-Archivierung ------------------------------------------------------------------------

def discover_archiver(section: Section) -> DiscoveryResult:
    for item, data in section.items():
        if data.get("archive_mode") not in (None, "off"):
            yield Service(item=item)


def check_archiver(item: str, params: Mapping[str, Any], section: Section) -> CheckResult:
    data = section.get(item)
    if data is not None and data.get("archive_mode") == "off":
        yield Result(state=State.WARN, summary="WAL-Archivierung wurde abgeschaltet")
        return
    data, problem = _block(item, section, "archiver")
    if problem:
        yield problem
        return
    a = data["archiver"]
    ok_age, fail_age = a.get("ok_age_s"), a.get("fail_age_s")
    failing = fail_age is not None and (ok_age is None or fail_age < ok_age)
    if failing:
        yield Result(state=State.CRIT, summary=f"Archivierung schlaegt fehl (zuletzt vor {render.timespan(fail_age)})")
    elif ok_age is not None:
        yield Result(state=State.OK, summary=f"Zuletzt archiviert vor {render.timespan(ok_age)}")
    else:
        yield Result(state=State.OK, summary="Noch nichts archiviert")
    yield from check_levels(float(a.get("ready") or 0), levels_upper=params.get("ready"),
                            metric_name="pg_wal_ready", render_func=_count, label="Wartende WAL-Dateien")
    yield Result(state=State.OK, notice=f"Archiviert: {a.get('archived')}, Fehlversuche: {a.get('failed')}")


check_plugin_postgres_health_archiver = CheckPlugin(
    name="postgres_health_archiver",
    sections=["postgres_health"],
    service_name="PostgreSQL %s WAL Archive",
    discovery_function=discover_archiver,
    check_function=check_archiver,
    check_ruleset_name="postgres_health_archiver",
    check_default_parameters={"ready": ("fixed", (10, 50))},
)


# ---- Lange Transaktionen ---------------------------------------------------------------------

def discover_transactions(section: Section) -> DiscoveryResult:
    yield from _discover(section, "transactions")


def check_transactions(item: str, params: Mapping[str, Any], section: Section) -> CheckResult:
    data, problem = _block(item, section, "transactions")
    if problem:
        yield problem
        return
    t = data["transactions"]
    for key, param, metric, label in (
        ("idle_s", "idle_s", "pg_idle_in_transaction_seconds", "Laengste 'idle in transaction'"),
        ("xact_s", "xact_s", "pg_transaction_seconds", "Aelteste Transaktion"),
        ("prepared_s", "prepared_s", "pg_prepared_seconds", "Aelteste vorbereitete Transaktion"),
    ):
        yield from check_levels(max(0.0, float(t.get(key) or 0)), levels_upper=params.get(param),
                                metric_name=metric, render_func=render.timespan, label=label,
                                notice_only=key == "prepared_s")
    yield Result(state=State.OK, notice=f"Vorbereitete Transaktionen: {t.get('prepared', 0)}")


check_plugin_postgres_health_transactions = CheckPlugin(
    name="postgres_health_transactions",
    sections=["postgres_health"],
    service_name="PostgreSQL %s Transactions",
    discovery_function=discover_transactions,
    check_function=check_transactions,
    check_ruleset_name="postgres_health_transactions",
    check_default_parameters={
        "idle_s": ("fixed", (300.0, 1800.0)),
        "xact_s": ("fixed", (3600.0, 14400.0)),
        "prepared_s": ("fixed", (600.0, 3600.0)),
    },
)


# ---- Sequenzen -------------------------------------------------------------------------------

def discover_sequences(section: Section) -> DiscoveryResult:
    yield from _discover(section, "sequences")


def check_sequences(item: str, params: Mapping[str, Any], section: Section) -> CheckResult:
    data, problem = _block(item, section, "sequences")
    if problem:
        yield problem
        return
    sequences = [s for s in data["sequences"] or [] if s.get("pct") is not None]
    unreadable = data.get("sequences_unreadable") or 0
    if not sequences:
        if unreadable:
            yield Result(state=State.UNKNOWN, summary=f"Keine Leserechte auf {unreadable} Sequenz(en)")
        else:
            yield Result(state=State.OK, summary="Keine benutzte Sequenz gefunden")
        return
    if unreadable:
        yield Result(state=State.OK, summary=f"{unreadable} ohne Leserecht nicht geprueft")
    top = sequences[0]
    yield from check_levels(float(top["pct"]), levels_upper=params.get("percent"),
                            metric_name="pg_sequence_percent", render_func=_percent,
                            label=f"Vollste Sequenz {top['db']}.{top['name']}")
    yield Result(state=State.OK,
                 notice="\n".join(f"{s['db']}.{s['name']}: {float(s['pct']):.1f} %" for s in sequences))


check_plugin_postgres_health_sequences = CheckPlugin(
    name="postgres_health_sequences",
    sections=["postgres_health"],
    service_name="PostgreSQL %s Sequences",
    discovery_function=discover_sequences,
    check_function=check_sequences,
    check_ruleset_name="postgres_health_sequences",
    check_default_parameters={"percent": ("fixed", (75.0, 90.0))},
)
