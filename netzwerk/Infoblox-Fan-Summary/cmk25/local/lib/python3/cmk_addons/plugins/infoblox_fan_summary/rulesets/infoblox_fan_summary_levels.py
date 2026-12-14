#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Check parameters for the service "Fan Summary" on Infoblox appliances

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
        title=Title("Infoblox fan summary"),
        help_text=Help(
            "Without a rule the worst fan state determines the service state "
            "(warning = WARN, failed = CRIT)."
        ),
        elements={
            "levels_not_ok": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Levels for the number of fans not working"),
                    help_text=Help(
                        "If set, the state is derived from the number of fans that are not "
                        "'working' instead of the worst single fan state."
                    ),
                    form_spec_template=Integer(unit_symbol="fans"),
                    level_direction=LevelDirection.UPPER,
                    prefill_fixed_levels=DefaultValue((1, 2)),
                ),
            ),
            "levels_lower_rpm": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Lower levels for the slowest fan"),
                    form_spec_template=Integer(unit_symbol="RPM"),
                    level_direction=LevelDirection.LOWER,
                    prefill_fixed_levels=DefaultValue((6000, 3000)),
                ),
            ),
        },
    )


rule_spec_infoblox_fan_summary = CheckParameters(
    name="infoblox_fan_summary",
    title=Title("Infoblox fan summary levels"),
    topic=Topic.NETWORKING,
    parameter_form=_form,
    condition=HostCondition(),
)
