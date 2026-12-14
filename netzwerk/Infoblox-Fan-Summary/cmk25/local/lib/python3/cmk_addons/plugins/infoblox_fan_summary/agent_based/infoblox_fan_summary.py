#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
# Infoblox fan summary (one service per host)
#
# Uses the parsed section "infoblox_node_services" (item -> (status, description)),
# takes all items "fan<N>" and condenses them into ONE service "Fan Summary":
# number of fans, worst state, list of fans that are not "working", minimum/maximum RPM.
# Enabled via discovery ruleset "infoblox_fan_summary_discovery"; optional levels via
# "Infoblox fan summary levels" (number of failed fans, minimum RPM).
# =============================================================================

import re
from collections.abc import Mapping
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
)

Section = Mapping[str, tuple[str, str]]

_STATE = {
    "working": State.OK,
    "warning": State.WARN,
    "failed": State.CRIT,
    "unexpected": State.UNKNOWN,
}
_FAN_ITEM = re.compile(r"^fan\d+$")
_RPM = re.compile(r"(\d+)\s*RPM", re.IGNORECASE)


def _fans(section: Section) -> dict[str, tuple[str, str]]:
    return {k: v for k, v in section.items() if _FAN_ITEM.match(k)}


def discover_infoblox_fan_summary(params: Mapping[str, Any], section: Section) -> DiscoveryResult:
    if params.get("enabled") and _fans(section):
        yield Service()


def check_infoblox_fan_summary(params: Mapping[str, Any], section: Section) -> CheckResult:
    fans = _fans(section)
    if not fans:
        yield Result(state=State.UNKNOWN, summary="No fans found")
        return

    total = len(fans)
    states = {k: _STATE.get(status, State.UNKNOWN) for k, (status, _d) in fans.items()}
    bad = {k: fans[k] for k, st in states.items() if st is not State.OK}
    worst = State.worst(*states.values())
    rpms = {}
    for k, (_status, desc) in fans.items():
        m = _RPM.search(desc or "")
        if m:
            rpms[k] = int(m.group(1))

    names = "; ".join(f"{k}: {s} ({d})" for k, (s, d) in sorted(bad.items())[:5])
    more = " ..." if len(bad) > 5 else ""

    user_levels = params.get("levels_not_ok")
    if user_levels and user_levels[0] != "no_levels":
        yield from check_levels(
            float(len(bad)),
            levels_upper=user_levels,
            metric_name="ib_fans_not_ok",
            render_func=lambda v: str(int(v)),
            label=f"Fans not working (of {total})",
        )
        if bad:
            yield Result(state=State.OK, summary=names + more)
    elif not bad:
        yield Result(state=State.OK, summary=f"{total} fans, all working")
        yield Metric("ib_fans_not_ok", 0)
    else:
        yield Result(state=worst, summary=f"{len(bad)} of {total} fans not working: {names}{more}")
        yield Metric("ib_fans_not_ok", len(bad))

    if rpms:
        low_k = min(rpms, key=rpms.get)
        high_k = max(rpms, key=rpms.get)
        lower = params.get("levels_lower_rpm")
        if lower and lower[0] != "no_levels":
            yield from check_levels(
                float(rpms[low_k]),
                levels_lower=lower,
                metric_name="ib_fan_rpm_min",
                render_func=lambda v: f"{int(v)} RPM",
                label=f"Slowest fan ({low_k})",
            )
        else:
            yield Result(state=State.OK, summary=f"Slowest: {rpms[low_k]} RPM ({low_k})")
            yield Metric("ib_fan_rpm_min", rpms[low_k])
        yield Result(state=State.OK, notice=f"Fastest: {rpms[high_k]} RPM ({high_k})")
        yield Metric("ib_fan_rpm_max", rpms[high_k])

    for k in sorted(fans):
        status, desc = fans[k]
        yield Result(state=State.OK, notice=f"{k}: {status}{f' ({desc})' if desc else ''}")


check_plugin_infoblox_fan_summary = CheckPlugin(
    name="infoblox_fan_summary",
    sections=["infoblox_node_services"],
    service_name="Fan Summary",
    discovery_function=discover_infoblox_fan_summary,
    discovery_ruleset_name="infoblox_fan_summary_discovery",
    discovery_ruleset_type=RuleSetType.MERGED,
    discovery_default_parameters={"enabled": False},
    check_function=check_infoblox_fan_summary,
    check_ruleset_name="infoblox_fan_summary",
    check_default_parameters={},
)
