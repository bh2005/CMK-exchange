#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Check parameters for the service "Fan Summary" (cisco_fantray_summary)

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    DefaultValue,
    DictElement,
    Dictionary,
    Integer,
    LevelDirection,
    SimpleLevels,
)
from cmk.rulesets.v1.rule_specs import CheckParameters, HostCondition, Topic


def _form() -> Dictionary:
    return Dictionary(
        title=Title("Cisco fan summary"),
        help_text=Help(
            "Without a rule the worst fan state determines the service state "
            "(powered down / partial failure = CRIT). With levels the state is derived "
            "from the number of fans that are not OK instead (e.g. tolerate one failed fan)."
        ),
        elements={
            "levels_not_ok": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Levels for the number of fans not OK"),
                    form_spec_template=Integer(unit_symbol="fans"),
                    level_direction=LevelDirection.UPPER,
                    prefill_fixed_levels=DefaultValue((1, 2)),
                ),
            ),
        },
    )


rule_spec_cisco_fantray_summary = CheckParameters(
    name="cisco_fantray_summary",
    title=Title("Cisco fan summary levels"),
    topic=Topic.NETWORKING,
    parameter_form=_form,
    condition=HostCondition(),
)
