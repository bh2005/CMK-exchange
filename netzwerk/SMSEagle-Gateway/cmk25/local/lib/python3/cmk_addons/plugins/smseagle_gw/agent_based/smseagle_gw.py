#!/usr/bin/env python3
"""SNMP checks for SMSEagle hardware SMS gateways.

The gateway publishes its state as NET-SNMP "extend" entries
(NET-SNMP-EXTEND-MIB::nsExtendOutput1Line). Every value is -1 when the device
has nothing to report, for example for an empty modem slot.
"""

from collections.abc import Mapping
from typing import Any

from cmk.agent_based.v2 import (
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    Metric,
    OIDEnd,
    Result,
    Service,
    SNMPSection,
    SNMPTree,
    State,
    StringTable,
    check_levels,
    exists,
    render,
)

_BASE = ".1.3.6.1.4.1.8072.1.3.2.3.1"
# index of the extend entry "GSM_Signal1": length followed by the ASCII codes
_SIGNAL1 = "11." + ".".join(str(ord(c)) for c in "GSM_Signal1")

Section = Mapping[str, str]


def _name_from_oid_end(oid_end: str) -> str:
    """'4.84.101.109.112' -> 'Temp' (length followed by ASCII codes)."""
    return "".join(chr(int(part)) for part in oid_end.split(".")[1:])


def parse_smseagle_gw(string_table: list[StringTable]) -> Section:
    return {_name_from_oid_end(oid_end): value.strip() for oid_end, value in string_table[0]}


snmp_section_smseagle_gw = SNMPSection(
    name="smseagle_gw",
    detect=exists(f"{_BASE}.2.{_SIGNAL1}"),
    fetch=[SNMPTree(base=_BASE, oids=[OIDEnd(), "2"])],
    parse_function=parse_smseagle_gw,
)


def _number(section: Section, key: str) -> float | None:
    try:
        value = float(section[key])
    except (KeyError, ValueError):
        return None
    return None if value == -1 else value


def _text(section: Section, key: str) -> str | None:
    value = section.get(key, "")
    return None if value in ("", "-1") else value


# --- modems ------------------------------------------------------------------


def discover_smseagle_gw_modem(section: Section) -> DiscoveryResult:
    for key, value in section.items():
        if not key.startswith("GSM_Signal"):
            continue
        item = key.removeprefix("GSM_Signal")
        state = section.get(f"GSM_ModemState{item}")
        # only enabled modems; a modem disabled later turns the service CRIT.
        # Old firmware has no modem state: take the modems that report a signal.
        if state == "on" or (state is None and _number(section, key) is not None):
            yield Service(item=item)


def check_smseagle_gw_modem(item: str, params: Mapping[str, Any], section: Section) -> CheckResult:
    if f"GSM_Signal{item}" not in section:
        return
    if section.get(f"GSM_ModemState{item}", "on") != "on":
        yield Result(state=State.CRIT, summary="Modem is disabled")
        return

    # SIM and registration state are not offered by old firmware (6.0x)
    sim = _text(section, f"SIM_State{item}")
    if f"SIM_State{item}" in section:
        ok = sim == "READY"
        yield Result(state=State.OK if ok else State.CRIT, summary=f"SIM: {sim or 'not available'}")

    registration = _text(section, f"SIM_RegState{item}")
    if f"SIM_RegState{item}" in section:
        ok = registration in ("Registered Home", "Registered Roaming")
        yield Result(state=State.OK if ok else State.CRIT, summary=registration or "Not registered")

    if network := _text(section, f"GSM_NetName{item}"):
        yield Result(state=State.OK, summary=f"Network: {network}")

    signal = _number(section, f"GSM_Signal{item}")
    if signal is None:
        yield Result(state=State.CRIT, summary="No signal")
        return
    yield from check_levels(
        signal,
        levels_lower=params.get("signal_lower"),
        metric_name="smseagle_signal",
        label="Signal",
        render_func=render.percent,
        boundaries=(0.0, 100.0),
    )


check_plugin_smseagle_gw_modem = CheckPlugin(
    name="smseagle_gw_modem",
    sections=["smseagle_gw"],
    service_name="SMS Modem %s",
    discovery_function=discover_smseagle_gw_modem,
    check_function=check_smseagle_gw_modem,
    check_ruleset_name="smseagle_gw_modem",
    check_default_parameters={"signal_lower": ("fixed", (30.0, 15.0))},
)


# --- messages ----------------------------------------------------------------


def discover_smseagle_gw_sms(section: Section) -> DiscoveryResult:
    if "FolderOutbox_Total" in section:
        yield Service()


def check_smseagle_gw_sms(params: Mapping[str, Any], section: Section) -> CheckResult:
    queued = _number(section, "FolderOutbox_Total")
    if queued is not None:
        yield from check_levels(
            queued,
            levels_upper=params.get("outbox_upper"),
            metric_name="smseagle_outbox",
            label="Waiting in outbox",
            render_func=lambda v: str(int(v)),
        )
    failed = _number(section, "FolderSent_Last24HSendErr")
    if failed is not None:
        yield from check_levels(
            failed,
            levels_upper=params.get("failed_upper"),
            metric_name="smseagle_failed_24h",
            label="Send errors in 24 h",
            render_func=lambda v: str(int(v)),
        )
    sent = _number(section, "FolderSent_Last24H")
    if sent is not None:
        yield Result(state=State.OK, summary=f"Sent in 24 h: {int(sent)}")
        yield Metric("smseagle_sent_24h", sent)
    month = _number(section, "FolderSent_Last1M")
    if month is not None:
        yield Result(state=State.OK, notice=f"Sent in the last month: {int(month)}")
        yield Metric("smseagle_sent_month", month)
    inbox = _number(section, "FolderInbox_Total")
    if inbox is not None:
        yield Result(state=State.OK, notice=f"Messages in inbox: {int(inbox)}")


check_plugin_smseagle_gw_sms = CheckPlugin(
    name="smseagle_gw_sms",
    sections=["smseagle_gw"],
    service_name="SMS Sending",
    discovery_function=discover_smseagle_gw_sms,
    check_function=check_smseagle_gw_sms,
    check_ruleset_name="smseagle_gw_sms",
    check_default_parameters={
        "outbox_upper": ("fixed", (5, 20)),
        "failed_upper": ("fixed", (1, 10)),
    },
)


# --- optional sensors --------------------------------------------------------


def discover_smseagle_gw_sensor(section: Section) -> DiscoveryResult:
    if _number(section, "Temp") is not None:
        yield Service(item="Temperature")
    if _number(section, "Humidity") is not None:
        yield Service(item="Humidity")


def check_smseagle_gw_sensor(item: str, section: Section) -> CheckResult:
    if item == "Temperature":
        value, metric, unit = _number(section, "Temp"), "temp", "°C"
    else:
        value, metric, unit = _number(section, "Humidity"), "humidity", "%"
    if value is None:
        yield Result(state=State.UNKNOWN, summary="Sensor delivers no value")
        return
    yield Result(state=State.OK, summary=f"{value:.1f} {unit}")
    yield Metric(metric, value)


check_plugin_smseagle_gw_sensor = CheckPlugin(
    name="smseagle_gw_sensor",
    sections=["smseagle_gw"],
    service_name="Sensor %s",
    discovery_function=discover_smseagle_gw_sensor,
    check_function=check_smseagle_gw_sensor,
)
