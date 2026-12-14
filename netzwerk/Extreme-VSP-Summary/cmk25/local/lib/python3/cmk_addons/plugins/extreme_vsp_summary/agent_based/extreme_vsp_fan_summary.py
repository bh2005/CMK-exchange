#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
# Extreme VSP fan summary (one service per host)
#
# Uses the parsed section "extreme_vsp_switches_fan" and condenses all "VSP Switch Fan ..."
# services into ONE service "Fan Summary": number of fans, fans not up, RPM min/max.
# Discovery only where the ruleset "extreme_vsp_fan_summary_discovery" enables it.
# =============================================================================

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

_STATE = {
    "2": (State.OK, "up"),
    "3": (State.CRIT, "down"),
    "1": (State.UNKNOWN, "unknown"),
}


def discover_extreme_vsp_fan_summary(
    params: Mapping[str, Any], section: Mapping[str, Any]
) -> DiscoveryResult:
    if params.get("enabled") and section:
        yield Service()


def check_extreme_vsp_fan_summary(
    params: Mapping[str, Any], section: Mapping[str, Any]
) -> CheckResult:
    if not section:
        yield Result(state=State.UNKNOWN, summary="No fans found")
        return

    total = len(section)
    status = {
        name: _STATE.get(info.operational_status, (State.UNKNOWN, "unknown"))
        for name, info in section.items()
    }
    bad = {n: s for n, s in status.items() if s[0] is not State.OK}
    names = "; ".join(f"{n}: {t}" for n, (_st, t) in sorted(bad.items())[:5])
    more = " ..." if len(bad) > 5 else ""

    user_levels = params.get("levels_not_ok")
    if user_levels and user_levels[0] != "no_levels":
        yield from check_levels(
            float(len(bad)),
            levels_upper=user_levels,
            render_func=lambda v: str(int(v)),
            label=f"Fans not up (of {total})",
        )
        if bad:
            yield Result(state=State.OK, summary=names + more)
    elif bad:
        yield Result(
            state=State.worst(*(s for s, _t in bad.values())),
            summary=f"{len(bad)} of {total} fans not up: {names}{more}",
        )
    else:
        yield Result(state=State.OK, summary=f"{total} fans, all up")
    yield Metric("vsp_fans_not_ok", float(len(bad)))

    rpms = {
        n: i.operational_speed_rpm
        for n, i in section.items()
        if i.operational_speed_rpm is not None
    }
    if rpms:
        slow = min(rpms, key=rpms.__getitem__)
        fast = max(rpms, key=rpms.__getitem__)
        yield from check_levels(
            rpms[slow],
            levels_lower=params.get("levels_lower_rpm"),
            metric_name="vsp_fan_rpm_min",
            render_func=lambda v: f"{v:.0f} RPM",
            label=f"Slowest ({slow})",
        )
        yield Result(state=State.OK, summary=f"Fastest: {rpms[fast]:.0f} RPM ({fast})")
        yield Metric("vsp_fan_rpm_max", rpms[fast])

    for name, info in sorted(section.items()):
        rpm = (
            f", {info.operational_speed_rpm:.0f} RPM"
            if info.operational_speed_rpm is not None
            else ""
        )
        yield Result(
            state=State.OK,
            notice=f"{name}: {status[name][1]}, speed {info.operational_speed}{rpm}",
        )


check_plugin_extreme_vsp_fan_summary = CheckPlugin(
    name="extreme_vsp_fan_summary",
    sections=["extreme_vsp_switches_fan"],
    service_name="Fan Summary",
    discovery_function=discover_extreme_vsp_fan_summary,
    discovery_ruleset_name="extreme_vsp_fan_summary_discovery",
    discovery_ruleset_type=RuleSetType.MERGED,
    discovery_default_parameters={"enabled": False},
    check_function=check_extreme_vsp_fan_summary,
    check_ruleset_name="extreme_vsp_fan_summary",
    check_default_parameters={},
)
