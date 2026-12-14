#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Check parameters for the service "Temperature Summary" (cisco_temperature_summary)

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    BooleanChoice,
    DefaultValue,
    DictElement,
    Dictionary,
    Float,
    LevelDirection,
    SimpleLevels,
)
from cmk.rulesets.v1.rule_specs import CheckParameters, HostCondition, Topic


def _form() -> Dictionary:
    return Dictionary(
        title=Title("Cisco temperature summary"),
        help_text=Help(
            "Thresholds for the service 'Temperature Summary'. Without a rule the thresholds "
            "reported by the device for each sensor are used (the worst sensor determines the state)."
        ),
        elements={
            "levels_upper": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Upper levels for the highest temperature"),
                    help_text=Help(
                        "Applied to the maximum temperature of all sensors on the host. "
                        "Combined with the device levels unless these are ignored below."
                    ),
                    form_spec_template=Float(unit_symbol="°C"),
                    level_direction=LevelDirection.UPPER,
                    prefill_fixed_levels=DefaultValue((50.0, 60.0)),
                ),
            ),
            "ignore_device_levels": DictElement(
                required=False,
                parameter_form=BooleanChoice(
                    title=Title("Ignore the levels reported by the device"),
                    label=Title("Only use the levels configured here"),
                    prefill=DefaultValue(True),
                ),
            ),
        },
    )


rule_spec_cisco_temperature_summary = CheckParameters(
    name="cisco_temperature_summary",
    title=Title("Cisco temperature summary levels"),
    topic=Topic.NETWORKING,
    parameter_form=_form,
    condition=HostCondition(),
)
