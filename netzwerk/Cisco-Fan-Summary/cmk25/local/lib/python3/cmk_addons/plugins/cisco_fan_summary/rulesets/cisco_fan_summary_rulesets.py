#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Rulesets for the "Fan Summary" of the classic CISCO-ENVMON fan table (plugin "cisco_fan"):
# discovery rule (enable the summary) and check parameters (levels for failed fans).

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    BooleanChoice,
    DefaultValue,
    DictElement,
    Dictionary,
    Integer,
    LevelDirection,
    SimpleLevels,
)
from cmk.rulesets.v1.rule_specs import CheckParameters, DiscoveryParameters, HostCondition, Topic


def _discovery_form() -> Dictionary:
    return Dictionary(
        title=Title("Cisco fan summary (ENVMON)"),
        help_text=Help(
            "Creates one service 'Fan Summary' that condenses all 'FAN ...' services of the "
            "classic CISCO-ENVMON fan table. Typically combined with a 'Disabled services' rule "
            "for the individual 'FAN ...' services."
        ),
        elements={
            "enabled": DictElement(
                required=True,
                parameter_form=BooleanChoice(
                    title=Title("Discover fan summary"),
                    prefill=DefaultValue(True),
                ),
            ),
        },
    )


def _levels_form() -> Dictionary:
    return Dictionary(
        title=Title("Cisco fan summary (ENVMON)"),
        help_text=Help(
            "Without a rule the worst fan state determines the service state. With levels the "
            "state is derived from the number of fans that are not normal instead."
        ),
        elements={
            "levels_not_ok": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Levels for the number of fans not normal"),
                    form_spec_template=Integer(unit_symbol="fans"),
                    level_direction=LevelDirection.UPPER,
                    prefill_fixed_levels=DefaultValue((1, 2)),
                ),
            ),
        },
    )


rule_spec_cisco_fan_summary_discovery = DiscoveryParameters(
    name="cisco_fan_summary_discovery",
    title=Title("Cisco fan summary, ENVMON (one service per host)"),
    topic=Topic.NETWORKING,
    parameter_form=_discovery_form,
)

rule_spec_cisco_fan_summary = CheckParameters(
    name="cisco_fan_summary",
    title=Title("Cisco fan summary levels, ENVMON"),
    topic=Topic.NETWORKING,
    parameter_form=_levels_form,
    condition=HostCondition(),
)
