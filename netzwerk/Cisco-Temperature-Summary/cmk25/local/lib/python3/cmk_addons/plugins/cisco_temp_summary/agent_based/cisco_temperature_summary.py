#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
# Cisco temperature summary (one service per host)
#
# Uses the parsed section "cisco_temperature" (no extra SNMP traffic) and condenses
# all temperature sensors (excluding transceiver/DOM sensors) into ONE service
# "Temperature Summary": maximum reading, per-group maxima, worst state according to
# each sensor's own device thresholds (optionally overridden by the rule
# "Cisco temperature summary levels").
#
# Discovery only where the ruleset "cisco_temperature_summary_discovery" enables it.
# =============================================================================

import math
import re
from collections import defaultdict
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

Section = Mapping[str, Mapping[str, Mapping[str, Any]]]


def _sensors(section: Section) -> dict[str, Mapping[str, Any]]:
    return {
        name: data
        for name, data in (section.get("8") or {}).items()
        if "transceiver" not in name.lower()
    }


def _group(name: str) -> str:
    # "module-24 CPU" -> "CPU", "module-3 VRM-3" -> "VRM", "module-3 TD2-1" -> "TD2",
    # "Fex-101 FixedModule-1" -> "Fex"
    if name.lower().startswith("fex"):
        return "Fex"
    tail = name.split(" ", 1)[1] if " " in name else name
    return re.sub(r"[-\d]+$", "", tail).strip() or tail


def discover_cisco_temperature_summary(
    params: Mapping[str, Any], section: Section
) -> DiscoveryResult:
    if params.get("enabled") and _sensors(section):
        yield Service()


def _sensor_state(data: Mapping[str, Any]) -> State:
    state = State(data["dev_state"][0]) if data.get("dev_state") else State.OK
    reading = data.get("reading")
    if reading is None or not math.isfinite(reading):
        return state
    upper = data.get("dev_levels_upper")
    if upper:
        if reading >= upper[1]:
            state = State.worst(state, State.CRIT)
        elif reading >= upper[0]:
            state = State.worst(state, State.WARN)
    lower = data.get("dev_levels_lower")
    if lower:
        if reading < lower[1]:
            state = State.worst(state, State.CRIT)
        elif reading < lower[0]:
            state = State.worst(state, State.WARN)
    return state


def check_cisco_temperature_summary(params: Mapping[str, Any], section: Section) -> CheckResult:
    sensors = _sensors(section)
    if not sensors:
        yield Result(state=State.UNKNOWN, summary="No temperature sensors found")
        return

    readings = {
        n: d["reading"]
        for n, d in sensors.items()
        if d.get("reading") is not None and math.isfinite(d["reading"])
    }
    ignore_device_levels = bool(params.get("ignore_device_levels"))
    worst = State.OK
    bad: list[str] = []
    groups: dict[str, list[tuple[float, str]]] = defaultdict(list)
    for name, data in sensors.items():
        st = State.OK if ignore_device_levels else _sensor_state(data)
        if st is not State.OK:
            worst = State.worst(worst, st)
            r = data.get("reading")
            text = (
                f"{name}: {r:.1f} °C"
                if r is not None and math.isfinite(r)
                else f"{name}: {data['dev_state'][1]}"
            )
            label = "WARN" if st is State.WARN else "CRIT" if st is State.CRIT else "UNKNOWN"
            bad.append(f"{text} ({label})")
        if name in readings:
            groups[_group(name)].append((readings[name], name))

    if readings:
        max_name = max(readings, key=readings.get)
        max_val = readings[max_name]
        upper = sensors[max_name].get("dev_levels_upper")
        user_levels = params.get("levels_upper")
        if user_levels and user_levels[0] != "no_levels":
            yield from check_levels(
                max_val,
                levels_upper=user_levels,
                metric_name="temp",
                render_func=lambda v: f"{v:.1f} °C",
                label=f"Max ({max_name})",
            )
            yield Result(state=State.OK, summary=f"{len(sensors)} sensors")
        else:
            yield Result(
                state=State.OK,
                summary=f"Max: {max_val:.1f} °C ({max_name}), {len(sensors)} sensors",
            )
            yield Metric("temp", max_val, levels=tuple(upper) if upper else None)
    else:
        yield Result(state=State.OK, summary=f"{len(sensors)} sensors, no readings")

    if bad:
        yield Result(
            state=worst,
            summary=f"{len(bad)} sensor(s) above/below levels: "
            + "; ".join(bad[:5])
            + (" ..." if len(bad) > 5 else ""),
        )

    for grp in sorted(groups):
        top = max(groups[grp])
        yield Result(
            state=State.OK,
            notice=f"{grp}: max {top[0]:.1f} °C ({top[1]}), {len(groups[grp])} sensors",
        )


check_plugin_cisco_temperature_summary = CheckPlugin(
    name="cisco_temperature_summary",
    sections=["cisco_temperature"],
    service_name="Temperature Summary",
    discovery_function=discover_cisco_temperature_summary,
    discovery_ruleset_name="cisco_temperature_summary_discovery",
    discovery_ruleset_type=RuleSetType.MERGED,
    discovery_default_parameters={"enabled": False},
    check_function=check_cisco_temperature_summary,
    check_ruleset_name="cisco_temperature_summary",
    check_default_parameters={},
)
