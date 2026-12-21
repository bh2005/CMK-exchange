#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
# Extreme VSP temperature summary (one service per host)
#
# Uses the parsed section "extreme_vsp_switches_temperature" (no extra SNMP traffic) and
# condenses all sensors ("VSP Switch CPU Temperature", "... MAC Temperature", ...) into ONE
# service "Temperature Summary": maximum reading, sensor count, per-sensor details.
# Discovery only where the ruleset "extreme_vsp_temperature_summary_discovery" enables it.
# =============================================================================

import math
from collections.abc import Mapping
from typing import Any

from cmk.agent_based.v2 import (
    check_levels,
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    Result,
    RuleSetType,
    Service,
    State,
)


def _readings(section: Mapping[str, Any]) -> dict[str, float]:
    # Some devices report 0xFFFFFFFF (4294967295) for sensors without a reading
    # (seen on PSU sensors of a 5320-16P-4XE) - drop implausible values.
    return {
        name: float(info.temperature)
        for name, info in section.items()
        if math.isfinite(float(info.temperature)) and -50.0 <= float(info.temperature) <= 200.0
    }


def discover_extreme_vsp_temperature_summary(
    params: Mapping[str, Any], section: Mapping[str, Any]
) -> DiscoveryResult:
    if params.get("enabled") and _readings(section):
        yield Service()


def check_extreme_vsp_temperature_summary(
    params: Mapping[str, Any], section: Mapping[str, Any]
) -> CheckResult:
    readings = _readings(section)
    if not readings:
        yield Result(state=State.UNKNOWN, summary="No temperature sensors found")
        return

    max_name = max(readings, key=readings.__getitem__)
    yield from check_levels(
        readings[max_name],
        levels_upper=params.get("levels_upper"),
        metric_name="temp",
        render_func=lambda v: f"{v:.1f} °C",
        label=f"Max ({max_name})",
    )
    yield Result(state=State.OK, summary=f"{len(readings)} sensors")
    for name, value in sorted(readings.items(), key=lambda kv: -kv[1]):
        yield Result(state=State.OK, notice=f"{name}: {value:.1f} °C")


check_plugin_extreme_vsp_temperature_summary = CheckPlugin(
    name="extreme_vsp_temperature_summary",
    sections=["extreme_vsp_switches_temperature"],
    service_name="Temperature Summary",
    discovery_function=discover_extreme_vsp_temperature_summary,
    discovery_ruleset_name="extreme_vsp_temperature_summary_discovery",
    discovery_ruleset_type=RuleSetType.MERGED,
    discovery_default_parameters={"enabled": False},
    check_function=check_extreme_vsp_temperature_summary,
    check_ruleset_name="extreme_vsp_temperature_summary",
    check_default_parameters={"levels_upper": ("fixed", (50.0, 60.0))},
)
