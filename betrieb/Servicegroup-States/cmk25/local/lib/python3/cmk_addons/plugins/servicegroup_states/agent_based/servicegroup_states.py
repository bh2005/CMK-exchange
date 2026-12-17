#!/usr/bin/env python3

"""
Service Group States Check Plugin

One service per monitored service group. The service alarms when either a
single member, a configurable amount of members or all members of the group
are in a problem state and/or stale.

Kuhn & Rueß GmbH
Consulting and Development
https://kuhn-ruess.de
"""
import json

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
)


STATE_NAMES = {0: "OK", 1: "WARN", 2: "CRIT", 3: "UNKNOWN"}

PROBLEM_STATES = {
    "warn": 1,
    "crit": 2,
    "unknown": 3,
}

MAX_DETAIL_LINES = 25

DEFAULT_PARAMETERS = {
    "problem": {
        "mode": ("any", None),
        "states": ["crit", "unknown"],
        "result": 2,
    },
    "stale": {
        "mode": ("any", None),
        "result": 1,
    },
    "ignore_acknowledged": False,
    "ignore_downtime": True,
    "ignore_host_down": False,
    "only_hard_states": True,
    "empty_group": 1,
    "site_error": 1,
}


def parse_servicegroup_states(string_table: StringTable) -> dict:
    """
    One json object per line. Groups are keyed by the service group name, a
    line with "site_errors" lists the sites which could not be queried.
    """
    parsed = {"groups": {}, "site_errors": []}
    for line in string_table:
        if not line or not line[0]:
            continue
        try:
            entry = json.loads(line[0])
        except json.JSONDecodeError:
            continue
        if "site_errors" in entry:
            parsed["site_errors"].extend(entry["site_errors"])
            continue
        name = entry.get("name")
        if name:
            parsed["groups"][name] = entry
    return parsed


agent_section_servicegroup_states = AgentSection(
    name="servicegroup_states",
    parse_function=parse_servicegroup_states,
)


def discover_servicegroup_states(section: dict) -> DiscoveryResult:
    """
    One service per service group
    """
    for name in section["groups"]:
        yield Service(item=name)


def _ignore_reason(service: dict, params: dict) -> str | None:
    """
    Why a member is not counted, None if it is counted. The services of this
    plugin are never counted, they would otherwise count their own state.
    """
    if service.get("own"):
        return "service group service"
    if params.get("ignore_downtime") and service.get("downtime"):
        return "downtime"
    if params.get("ignore_host_down") and service.get("host_down"):
        return "host not UP"
    if params.get("ignore_acknowledged") and service.get("ack"):
        return "acknowledged"
    return None


def _triggered(mode: tuple, count: int, total: int) -> bool:
    """
    Evaluate the configured trigger mode
    """
    kind, value = mode
    if count == 0:
        return False
    if kind == "all":
        return total > 0 and count >= total
    if kind == "at_least":
        return count >= value
    if kind == "percent":
        return total > 0 and (count / total * 100.0) >= value
    return True


def _mode_text(mode: tuple) -> str:
    """
    Human readable trigger description
    """
    kind, value = mode
    if kind == "all":
        return "all members"
    if kind == "at_least":
        return f"at least {value}"
    if kind == "percent":
        return f"at least {value}% of the members"
    return "at least one member"


def _is_are(count: int) -> str:
    """
    Verb form for the affected count
    """
    return "is" if count == 1 else "are"


def _plural(count: int) -> str:
    """
    Singular or plural for the member count
    """
    return "service" if count == 1 else "services"


def _details(headline: str, services: list) -> str:
    """
    Build the long output for the affected services
    """
    lines = [headline]
    for service in services[:MAX_DETAIL_LINES]:
        site = f"[{service['site']}] " if service.get("site") else ""
        state = STATE_NAMES.get(service.get("state"), "UNKNOWN")
        flags = []
        if service.get("stale"):
            flags.append("stale")
        if service.get("pending"):
            flags.append("pending")
        if service.get("ack"):
            flags.append("acknowledged")
        if service.get("downtime"):
            flags.append("downtime")
        if service.get("host_down"):
            flags.append("host not UP")
        if not service.get("hard"):
            flags.append("soft")
        suffix = f" ({', '.join(flags)})" if flags else ""
        output = service.get("output", "")
        output = f" - {output}" if output else ""
        lines.append(f"{site}{service['host']} / {service['service']}: {state}{suffix}{output}")
    if len(services) > MAX_DETAIL_LINES:
        lines.append(f"... and {len(services) - MAX_DETAIL_LINES} more")
    return "\n".join(lines)


def check_servicegroup_states(item: str, params: dict, section: dict) -> CheckResult:
    """
    Evaluate one service group
    """
    site_errors = section.get("site_errors", [])
    group = section["groups"].get(item)
    if group is None:
        if site_errors:
            yield Result(
                state=State.UNKNOWN,
                summary="Service group not reported, sites not reachable: " + "; ".join(site_errors),
            )
        return

    if site_errors:
        yield Result(
            state=State(params.get("site_error", 1)),
            summary=f"Counts incomplete, sites not reachable: {len(site_errors)}",
            details="\n".join(site_errors),
        )

    total = group.get("total", 0)
    counts = group.get("counts", {})
    services = group.get("services", [])

    alias = group.get("alias") or ""
    headline = f"{total} {_plural(total)}"
    if alias and alias != item:
        headline = f"{alias}: {headline}"
    yield Result(
        state=State.OK,
        summary=headline,
        details=(
            f"OK: {counts.get('ok', 0)}, WARN: {counts.get('warn', 0)}, "
            f"CRIT: {counts.get('crit', 0)}, UNKNOWN: {counts.get('unknown', 0)}, "
            f"PENDING: {counts.get('pending', 0)}"
        ),
    )

    yield Metric("servicegroup_services", total)

    if not total:
        yield Result(
            state=State(params.get("empty_group", 1)),
            summary="Service group is empty",
        )
        return

    candidates = []
    ignored: dict[str, int] = {}
    for service in services:
        reason = _ignore_reason(service, params)
        if reason is None:
            candidates.append(service)
        else:
            ignored[reason] = ignored.get(reason, 0) + 1

    # Members which are not counted do not belong to the group size either,
    # otherwise "all members" and "percent" can never trigger while members
    # are in a downtime.
    num_ignored = sum(ignored.values())
    counted = max(total - num_ignored, 0)
    yield Metric("servicegroup_services_ignored", num_ignored)
    if num_ignored:
        yield Result(
            state=State.OK,
            summary=f"{num_ignored} not counted",
            details="Not counted: " + ", ".join(
                f"{reason}: {count}" for reason, count in sorted(ignored.items())
            ),
        )
    if not counted:
        yield Metric("servicegroup_services_problem", 0)
        yield Metric("servicegroup_services_stale", 0)
        yield Result(state=State.OK, summary="No member left to evaluate")
        return

    only_hard = params.get("only_hard_states", True)

    problem_config = params.get("problem")
    problem_services = []
    if problem_config:
        wanted = {PROBLEM_STATES[name] for name in problem_config.get("states", [])}
        problem_services = [
            service
            for service in candidates
            if service.get("state") in wanted
            and not service.get("pending")
            and (service.get("hard") or not only_hard)
        ]

    stale_config = params.get("stale")
    stale_services = []
    if stale_config:
        stale_services = [service for service in candidates if service.get("stale")]

    yield Metric("servicegroup_services_problem", len(problem_services))
    yield Metric("servicegroup_services_stale", len(stale_services))

    if problem_config:
        mode = tuple(problem_config.get("mode", ("any", None)))
        count = len(problem_services)
        state_names = ", ".join(
            STATE_NAMES[PROBLEM_STATES[name]] for name in problem_config.get("states", [])
        )
        if _triggered(mode, count, counted):
            yield Result(
                state=State(problem_config.get("result", 2)),
                summary=f"{count} of {counted} {_plural(counted)} in state {state_names}",
                details=_details(
                    f"Services in state {state_names} ({_mode_text(mode)} triggers):",
                    problem_services,
                ),
            )
        elif count:
            yield Result(
                state=State.OK,
                notice=f"{count} of {counted} {_plural(counted)} in state {state_names} "
                       f"(below trigger: {_mode_text(mode)})",
                details=_details(f"Services in state {state_names}:", problem_services),
            )

    if stale_config:
        mode = tuple(stale_config.get("mode", ("any", None)))
        count = len(stale_services)
        if _triggered(mode, count, counted):
            yield Result(
                state=State(stale_config.get("result", 1)),
                summary=f"{count} of {counted} {_plural(counted)} {_is_are(count)} stale",
                details=_details(f"Stale services ({_mode_text(mode)} triggers):", stale_services),
            )
        elif count:
            yield Result(
                state=State.OK,
                notice=f"{count} of {counted} {_plural(counted)} {_is_are(count)} stale "
                       f"(below trigger: {_mode_text(mode)})",
                details=_details("Stale services:", stale_services),
            )


check_plugin_servicegroup_states = CheckPlugin(
    name="servicegroup_states",
    service_name="Service Group %s",
    discovery_function=discover_servicegroup_states,
    check_function=check_servicegroup_states,
    check_default_parameters=DEFAULT_PARAMETERS,
    check_ruleset_name="servicegroup_states",
)
