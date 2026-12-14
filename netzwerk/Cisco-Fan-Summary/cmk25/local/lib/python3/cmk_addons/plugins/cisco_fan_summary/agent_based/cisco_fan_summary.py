#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
# Cisco fan summary for the classic CISCO-ENVMON fan table (plugin "cisco_fan")
#
# Services like "FAN Switch 1 - FAN - T1 1", "FAN Chassis Fan Tray 2" are condensed into
# ONE service "Fan Summary" per host: number of fans, worst state, list of fans that are
# not normal. Enabled via discovery ruleset "cisco_fan_summary_discovery"; optional levels
# on the number of failed fans via rule "Cisco fan summary (ENVMON) levels".
# =============================================================================

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from cmk.agent_based.v2 import (
    check_levels,
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    Metric,
    Result,
    RuleSetType,
    Service,
    State,
    StringTable,
)
from cmk.plugins.cisco.lib_sensor_item import cisco_sensor_item

_STATE_MAP = {
    "1": (State.OK, "normal"),
    "2": (State.WARN, "warning"),
    "3": (State.CRIT, "critical"),
    "4": (State.CRIT, "shutdown"),
    "6": (State.CRIT, "not functioning"),
    "5": (State.UNKNOWN, "not present"),
}
_DISCOVERABLE = {"1", "2", "3", "4", "6"}  # same as the single "FAN %s" check


def _fans(section: StringTable) -> dict[str, tuple[State, str]]:
    fans: dict[str, tuple[State, str]] = {}
    for line in section:
        if len(line) < 3 or line[1] not in _DISCOVERABLE:
            continue
        fans[cisco_sensor_item(line[0], line[-1])] = _STATE_MAP[line[1]]
    return fans


def discover_cisco_fan_summary(params: Mapping[str, Any], section: StringTable) -> DiscoveryResult:
    if params.get("enabled") and _fans(section):
        yield Service()


def check_cisco_fan_summary(params: Mapping[str, Any], section: StringTable) -> CheckResult:
    fans = _fans(section)
    if not fans:
        yield Result(state=State.UNKNOWN, summary="No fans found")
        return

    total = len(fans)
    bad = {n: (st, txt) for n, (st, txt) in fans.items() if st is not State.OK}
    worst = State.worst(*(st for st, _ in fans.values()))
    names = "; ".join(f"{n}: {t}" for n, (_s, t) in sorted(bad.items())[:5])
    more = " ..." if len(bad) > 5 else ""

    user_levels = params.get("levels_not_ok")
    if user_levels and user_levels[0] != "no_levels":
        yield from check_levels(
            float(len(bad)),
            levels_upper=user_levels,
            metric_name="fans_not_ok",
            render_func=lambda v: str(int(v)),
            label=f"Fans not normal (of {total})",
        )
        if bad:
            yield Result(state=State.OK, summary=names + more)
        yield Metric("fans_ok", total - len(bad))
    else:
        if not bad:
            yield Result(state=State.OK, summary=f"{total} fans, all normal")
        else:
            yield Result(state=worst, summary=f"{len(bad)} of {total} fans not normal: {names}{more}")
        yield Metric("fans_ok", total - len(bad))
        yield Metric("fans_not_ok", len(bad))

    overview = Counter(txt for _st, txt in fans.values())
    yield Result(
        state=State.OK,
        notice="Overview: " + ", ".join(f"{n}x {t}" for t, n in sorted(overview.items())),
    )
    for name, (_st, txt) in sorted(fans.items()):
        yield Result(state=State.OK, notice=f"{name}: {txt}")


check_plugin_cisco_fan_summary = CheckPlugin(
    name="cisco_fan_summary",
    sections=["cisco_fan"],
    service_name="Fan Summary",
    discovery_function=discover_cisco_fan_summary,
    discovery_ruleset_name="cisco_fan_summary_discovery",
    discovery_ruleset_type=RuleSetType.MERGED,
    discovery_default_parameters={"enabled": False},
    check_function=check_cisco_fan_summary,
    check_ruleset_name="cisco_fan_summary",
    check_default_parameters={},
)
