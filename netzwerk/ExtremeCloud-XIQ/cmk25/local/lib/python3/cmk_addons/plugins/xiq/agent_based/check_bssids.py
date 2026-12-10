#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
# Checkmk agent_based API v2 - XIQ BSSID per SSID and band (on AP piggyback host)
#
# One service per selected (SSID, band) on an AP, showing the BSSID (MAC).
# Analog to the Cisco WLC "AP MAC address" check.
#
# Selection via discovery ruleset "xiq_bssid_discovery":
#   - SSIDs (fnmatch patterns, case-insensitive; empty = all SSIDs)
#   - Bands (2.4GHz / 5GHz / 6GHz)
# Without a matching rule no service is discovered (default: no bands).
# =============================================================================

from collections.abc import Iterable, Mapping
from fnmatch import fnmatchcase
from typing import Any

from cmk.agent_based.v2 import (
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    Result,
    RuleSetType,
    Service,
    State,
)

BANDS = ("2.4GHz", "5GHz", "6GHz")
# rule value -> section frequency
BAND_MAP = {"band_2_4": "2.4GHz", "band_5": "5GHz", "band_6": "6GHz"}


def _entries(section: Mapping[str, Any] | None) -> Iterable[tuple[str, str, str, Mapping[str, Any]]]:
    """Yield (ssid, band, bssid, radio) for every WLAN on every radio."""
    if not section:
        return
    for radio in section.get("_radios") or []:
        band = radio.get("frequency")
        if band not in BANDS:
            continue
        for wlan in radio.get("wlans") or []:
            ssid = (wlan.get("ssid") or "").strip()
            bssid = (wlan.get("bssid") or "").strip()
            if ssid and bssid:
                yield ssid, band, bssid, radio


def _ssid_selected(ssid: str, patterns: list[str]) -> bool:
    if not patterns:
        return True
    return any(fnmatchcase(ssid.lower(), p.strip().lower()) for p in patterns if p.strip())


def discover_xiq_bssid(
    params: Mapping[str, Any],
    section: Mapping[str, Any] | None,
) -> DiscoveryResult:
    bands = {BAND_MAP.get(b, b) for b in (params.get("bands") or [])}
    if not bands:
        return
    patterns = list(params.get("ssids") or [])
    seen: set[str] = set()
    for ssid, band, _bssid, _radio in _entries(section):
        if band in bands and _ssid_selected(ssid, patterns):
            item = f"{ssid} {band}"
            if item not in seen:
                seen.add(item)
                yield Service(item=item)


def check_xiq_bssid(item: str, section: Mapping[str, Any] | None) -> CheckResult:
    ssid, _, band = item.rpartition(" ")
    for e_ssid, e_band, bssid, radio in _entries(section):
        if e_ssid == ssid and e_band == band:
            yield Result(state=State.OK, summary=bssid)
            details = [f"Radio: {radio.get('radio_name', '')}"]
            if radio.get("channel_number"):
                details.append(f"Channel: {radio['channel_number']}")
            if radio.get("radio_mac"):
                details.append(f"Radio MAC: {radio['radio_mac']}")
            yield Result(state=State.OK, notice=", ".join(details))
            return
    yield Result(state=State.WARN, summary=f"SSID {ssid} not found on {band}")


check_plugin_xiq_bssid = CheckPlugin(
    name="xiq_bssid",
    sections=["xiq_radio_information"],
    service_name="XIQ BSSID %s",
    discovery_function=discover_xiq_bssid,
    discovery_ruleset_name="xiq_bssid_discovery",
    discovery_ruleset_type=RuleSetType.MERGED,
    discovery_default_parameters={"bands": [], "ssids": []},
    check_function=check_xiq_bssid,
)
