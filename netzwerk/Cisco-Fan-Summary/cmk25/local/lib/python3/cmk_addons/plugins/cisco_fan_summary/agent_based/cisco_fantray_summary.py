#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
# Cisco fan tray summary (one service per host)
#
# Uses the parsed section "cisco_fantray" (dict: item -> (State, text)) and condenses
# all fans into ONE service "Fan Summary": total count, worst state, list of fans
# that are not OK. Enabled via discovery ruleset "cisco_fantray_summary_discovery";
# optional levels on the number of failed fans via rule "Cisco fan summary levels".
# =============================================================================

from collections import Counter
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

Section = Mapping[str, tuple[State, str]]


def discover_cisco_fantray_summary(params: Mapping[str, Any], section: Section) -> DiscoveryResult:
    if params.get("enabled") and section:
        yield Service()


def check_cisco_fantray_summary(params: Mapping[str, Any], section: Section) -> CheckResult:
    if not section:
        yield Result(state=State.UNKNOWN, summary="No fans found")
        return

    bad = {name: (st, txt) for name, (st, txt) in section.items() if st is not State.OK}
    worst = State.worst(*(st for st, _ in section.values()))
    total = len(section)
    names = "; ".join(f"{n}: {t}" for n, (_s, t) in sorted(bad.items())[:5])
    more = " ..." if len(bad) > 5 else ""

    user_levels = params.get("levels_not_ok")
    if user_levels and user_levels[0] != "no_levels":
        # state derived from the NUMBER of fans that are not OK (device states only listed)
        yield from check_levels(
            float(len(bad)),
            levels_upper=user_levels,
            metric_name="fans_not_ok",
            render_func=lambda v: str(int(v)),
            label=f"Fans not OK (of {total})",
        )
        if bad:
            yield Result(state=State.OK, summary=names + more)
        yield Metric("fans_ok", total - len(bad))
    else:
        if not bad:
            yield Result(state=State.OK, summary=f"{total} fans, all OK (powered on)")
        else:
            yield Result(
                state=worst,
                summary=f"{len(bad)} of {total} fans not OK: {names}{more}",
            )
        yield Metric("fans_ok", total - len(bad))
        yield Metric("fans_not_ok", len(bad))

    states = Counter(txt for _st, txt in section.values())
    yield Result(
        state=State.OK,
        notice="Overview: " + ", ".join(f"{n}x {t}" for t, n in sorted(states.items())),
    )
    for name, (_st, txt) in sorted(section.items()):
        yield Result(state=State.OK, notice=f"{name}: {txt}")


check_plugin_cisco_fantray_summary = CheckPlugin(
    name="cisco_fantray_summary",
    sections=["cisco_fantray"],
    service_name="Fan Summary",
    discovery_function=discover_cisco_fantray_summary,
    discovery_ruleset_name="cisco_fantray_summary_discovery",
    discovery_ruleset_type=RuleSetType.MERGED,
    discovery_default_parameters={"enabled": False},
    check_function=check_cisco_fantray_summary,
    check_ruleset_name="cisco_fantray_summary",
    check_default_parameters={},
)
