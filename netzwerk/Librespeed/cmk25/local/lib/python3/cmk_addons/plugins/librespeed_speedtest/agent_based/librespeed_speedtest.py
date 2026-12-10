#!/usr/bin/env python3
"""LibreSpeed Speedtest: reale Geschwindigkeit eines Standorts zum LibreSpeed-Server.

Agentensektion <<<librespeed_speedtest:sep(0)>>> (eine JSON-Zeile, siehe librespeed_speedtest.py).
Ablage (Checkmk >= 2.3, getestet gegen 2.5):
    ~/local/lib/python3/cmk_addons/plugins/librespeed_speedtest/agent_based/librespeed_speedtest.py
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
    Result,
    Service,
    State,
    StringTable,
    check_levels,
)

MAX_AGE_S = 20 * 60  # Messung aelter als 20 Minuten gilt als veraltet; bei laengerem Takt: 2 Takte + 10 Minuten

Section = Mapping[str, Any]


def parse_librespeed_speedtest(string_table: StringTable) -> Section | None:
    if not string_table:
        return None
    try:
        data = json.loads(" ".join(string_table[0]))
    except (json.JSONDecodeError, IndexError):
        return {"error": "parse"}
    return data if isinstance(data, dict) else {"error": "parse"}


agent_section_librespeed_speedtest = AgentSection(
    name="librespeed_speedtest",
    parse_function=parse_librespeed_speedtest,
)


def discover_librespeed_speedtest(section: Section) -> DiscoveryResult:
    yield Service()


def _levels(params: Mapping[str, Any], key: str):
    lv = params.get(key)
    return None if not lv or lv[0] == "no_levels" else lv


def check_librespeed_speedtest(params: Mapping[str, Any], section: Section) -> CheckResult:
    server = section.get("server", "?")

    if section.get("error") == "no_server":
        yield Result(state=State.UNKNOWN, summary="Kein LibreSpeed-Server konfiguriert (/etc/check_mk/librespeed_speedtest.cfg, Eintrag server)")
        return
    if section.get("error") == "unreachable":
        yield Result(
            state=State(params.get("unreachable_state", 2)),
            summary=f"Speedtest-Server {server} nicht erreichbar "
                    f"(keine Antwort auf {section.get('pings', '?')} Anfragen)",
        )
        return
    if section.get("error"):
        yield Result(state=State.UNKNOWN, summary=f"Ausgabe des Agent-Plugins nicht lesbar ({section['error']})")
        return

    name = str(server).rsplit(":", 1)[0]  # ohne Port
    via = " (über Proxy)" if section.get("proxy") else ""
    yield Result(state=State.OK, summary=f"Server: {name}{via}")

    ts = section.get("ts")
    if isinstance(ts, (int, float)):
        age = time.time() - ts
        interval = section.get("interval_s")
        max_age = max(MAX_AGE_S, 2 * interval + 600) if isinstance(interval, (int, float)) else MAX_AGE_S
        if age > max_age:
            yield Result(state=State.WARN, summary=f"Messung veraltet ({int(age // 60)} Minuten alt)")

    mbit = lambda v: f"{v:.1f} Mbit/s"  # noqa: E731
    ms = lambda v: f"{v:.1f} ms"  # noqa: E731

    for key, label, metric, rend, direction in (
        ("down_mbit", "Download", "speedtest_download", mbit, "lower"),
        ("up_mbit", "Upload", "speedtest_upload", mbit, "lower"),
        ("latency_ms", "Latenz", "speedtest_latency", ms, "upper"),
        ("jitter_ms", "Jitter", "speedtest_jitter", ms, "upper"),
    ):
        value = section.get(key)
        if value is None:
            yield Result(state=State.WARN, summary=f"{label}: Messung unvollstaendig")
            continue
        lv = _levels(params, key)
        yield from check_levels(
            float(value),
            levels_lower=lv if direction == "lower" else None,
            levels_upper=lv if direction == "upper" else None,
            metric_name=metric,
            render_func=rend,
            label=label,
        )

    loss = section.get("loss_pct")
    if loss is not None:
        yield from check_levels(
            float(loss),
            levels_upper=_levels(params, "loss_pct"),
            metric_name="speedtest_loss",
            render_func=lambda v: f"{v:.0f} %",
            label="Verlust",
            boundaries=(0, 100),
        )

    yield Result(state=State.OK, notice=f"Ziel: {server}, Streams: {section.get('streams', '?')}")


check_plugin_librespeed_speedtest = CheckPlugin(
    name="librespeed_speedtest",
    service_name="LibreSpeed Speedtest",
    discovery_function=discover_librespeed_speedtest,
    check_function=check_librespeed_speedtest,
    check_ruleset_name="librespeed_speedtest",
    check_default_parameters={},
)
