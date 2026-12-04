#!/usr/bin/env python3
"""Regelsätze zum CVE-Scanner."""

from cmk.rulesets.v1 import Title
from cmk.rulesets.v1.form_specs import (
    DefaultValue,
    DictElement,
    Dictionary,
    Integer,
    LevelDirection,
    ServiceState,
    SimpleLevels,
    TimeMagnitude,
    TimeSpan,
)
from cmk.rulesets.v1.rule_specs import CheckParameters, HostCondition, Topic


def _count_levels(title: Title, warn: int, crit: int) -> DictElement:
    return DictElement(
        parameter_form=SimpleLevels(
            title=title,
            level_direction=LevelDirection.UPPER,
            form_spec_template=Integer(),
            prefill_fixed_levels=DefaultValue((warn, crit)),
        )
    )


def _age_levels(title: Title, warn_h: int, crit_h: int) -> DictElement:
    return DictElement(
        parameter_form=SimpleLevels(
            title=title,
            level_direction=LevelDirection.UPPER,
            form_spec_template=TimeSpan(
                displayed_magnitudes=[TimeMagnitude.DAY, TimeMagnitude.HOUR]
            ),
            prefill_fixed_levels=DefaultValue((warn_h * 3600.0, crit_h * 3600.0)),
        )
    )


def _form_host() -> Dictionary:
    return Dictionary(
        elements={
            "kev_state": DictElement(
                parameter_form=ServiceState(
                    title=Title("State for actively exploited CVEs (CISA KEV)"),
                    prefill=DefaultValue(ServiceState.CRIT),
                )
            ),
            "critical_levels": _count_levels(Title("Critical CVEs"), 1, 5),
            "high_levels": _count_levels(Title("High CVEs"), 10, 50),
            "scan_age": _age_levels(Title("Age of the last scan"), 36, 54),
            "inventory_age": _age_levels(Title("Age of the inventory data"), 720, 1440),
        }
    )


def _form_run() -> Dictionary:
    return Dictionary(elements={"scan_age": _age_levels(Title("Age of the last scan"), 36, 54)})


rule_spec_cve_scanner = CheckParameters(
    name="cve_scanner",
    title=Title("CVE scan results"),
    topic=Topic.APPLICATIONS,
    parameter_form=_form_host,
    condition=HostCondition(),
)

rule_spec_cve_scanner_run = CheckParameters(
    name="cve_scanner_run",
    title=Title("CVE scanner run"),
    topic=Topic.APPLICATIONS,
    parameter_form=_form_run,
    condition=HostCondition(),
)
