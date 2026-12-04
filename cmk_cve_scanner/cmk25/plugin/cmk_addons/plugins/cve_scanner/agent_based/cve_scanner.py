#!/usr/bin/env python3
"""Checkmk 2.5 Check-Plugin zum checkmk_cve_scanner.

Sektionen:
  cve_scanner      Ergebnis je Host (per Piggyback)
  cve_scanner_run  Zustand des Scanlaufs (Host, auf dem der Scanner läuft)
"""

import json
import time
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

SCAN_AGE = ("fixed", (36 * 3600.0, 54 * 3600.0))


def parse_json_section(string_table: StringTable) -> Section | None:
    for row in string_table:
        try:
            data = json.loads(row[0])
        except (IndexError, ValueError):
            continue
        if isinstance(data, dict) and "scan_ts" in data:
            return data
    return None


def _count(value: float) -> str:
    return str(int(value))


def _scan_age(section: Section, params: Mapping[str, Any]) -> CheckResult:
    yield from check_levels(
        max(0.0, time.time() - section["scan_ts"]),
        levels_upper=params.get("scan_age"),
        metric_name="cve_scan_age",
        render_func=render.timespan,
        label="Letzter Scan vor",
    )


# ── Service je Host ──────────────────────────────────────────────────────────


def discover_cve_scanner(section: Section) -> DiscoveryResult:
    yield Service()


def check_cve_scanner(params: Mapping[str, Any], section: Section) -> CheckResult:
    if not section.get("readable", True):
        yield Result(state=State.UNKNOWN, summary="Inventory nicht lesbar, Host wurde nicht geprüft")
        yield from _scan_age(section, params)
        return

    kev = section.get("kev", 0)
    if kev is None:  # KEV-Liste war nicht verfügbar – nicht als 0 ausgeben
        yield Result(state=State.UNKNOWN, summary="Aktiv ausgenutzt (KEV): nicht geprüft")
    else:
        yield Result(
            state=State(params.get("kev_state", 2)) if kev else State.OK,
            summary=f"Aktiv ausgenutzt (KEV): {kev}",
        )
        yield Metric("cve_kev", kev)

    for key, label in (("critical", "Critical"), ("high", "High")):
        yield from check_levels(
            section.get(key, 0),
            levels_upper=params.get(f"{key}_levels"),
            metric_name=f"cve_{key}",
            render_func=_count,
            label=label,
        )
    for key, label in (("medium", "Medium"), ("low", "Low"), ("unrated", "Ohne Bewertung")):
        yield from check_levels(
            section.get(key, 0),
            metric_name=f"cve_{key}",
            render_func=_count,
            label=label,
            notice_only=True,
        )

    if section.get("unimportant"):
        yield Metric("cve_unimportant", section["unimportant"])
        text = f"Laut Distribution unwichtig: {section['unimportant']}"
        if section.get("kev_unimportant"):
            # in der KEV-Liste, aber für dieses Paket ohne Auswirkung: sichtbar, ohne Alarm
            yield Result(state=State.OK, summary=f"{text} (davon in KEV: {section['kev_unimportant']})")
        else:
            yield Result(state=State.OK, notice=text)

    failed = section.get("failed", 0)
    if failed:
        yield Result(
            state=State.UNKNOWN,
            summary=f"Unvollständig: {failed} von {section.get('packages', 0)} Paketen nicht geprüft",
        )
    else:
        yield Result(state=State.OK, notice=f"Geprüfte Pakete: {section.get('packages', 0)}")

    yield from _scan_age(section, params)

    if section.get("inventory_ts"):
        # Zeitpunkt der Inventory-Datei; Checkmk schreibt sie nur bei Änderungen
        yield from check_levels(
            max(0.0, time.time() - section["inventory_ts"]),
            levels_upper=params.get("inventory_age"),
            render_func=render.timespan,
            label="Inventory-Stand vor",
            notice_only=True,
        )

    if section.get("top"):
        yield Result(
            state=State.OK,
            notice="Wichtigste Funde:\n" + "\n".join(section["top"]),
        )


agent_section_cve_scanner = AgentSection(name="cve_scanner", parse_function=parse_json_section)

check_plugin_cve_scanner = CheckPlugin(
    name="cve_scanner",
    service_name="CVE Scan",
    discovery_function=discover_cve_scanner,
    check_function=check_cve_scanner,
    check_ruleset_name="cve_scanner",
    check_default_parameters={
        "kev_state": 2,
        "critical_levels": ("fixed", (1, 5)),
        "high_levels": ("fixed", (10, 50)),
        "scan_age": SCAN_AGE,
    },
)


# ── Zustand des Scanlaufs ────────────────────────────────────────────────────


def discover_cve_scanner_run(section: Section) -> DiscoveryResult:
    yield Service()


def check_cve_scanner_run(params: Mapping[str, Any], section: Section) -> CheckResult:
    yield from _scan_age(section, params)
    yield Result(state=State.OK, summary=f"Hosts: {section.get('hosts', 0)}")
    yield Metric("cve_hosts", section.get("hosts", 0))

    errors = section.get("errors") or {}
    if errors:
        text = ", ".join(f"{source}: {n}" for source, n in sorted(errors.items()))
        yield Result(state=State.WARN, summary=f"Fehler je Quelle: {text}")
    for key, label in (
        ("incomplete", "Hosts unvollständig"),
        ("unreadable", "Inventory nicht lesbar"),
        ("unchecked", "Hosts noch nie geprüft"),
    ):
        if section.get(key):
            yield Result(state=State.WARN, summary=f"{label}: {section[key]}")
    if section.get("unsupported"):
        yield Result(state=State.OK, summary=f"Nicht unterstütztes System: {section['unsupported']}")
    yield Result(state=State.OK, notice="Quellen: " + ", ".join(section.get("sources", [])))


agent_section_cve_scanner_run = AgentSection(
    name="cve_scanner_run", parse_function=parse_json_section
)

check_plugin_cve_scanner_run = CheckPlugin(
    name="cve_scanner_run",
    service_name="CVE Scanner Run",
    discovery_function=discover_cve_scanner_run,
    check_function=check_cve_scanner_run,
    check_ruleset_name="cve_scanner_run",
    check_default_parameters={"scan_age": SCAN_AGE},
)
