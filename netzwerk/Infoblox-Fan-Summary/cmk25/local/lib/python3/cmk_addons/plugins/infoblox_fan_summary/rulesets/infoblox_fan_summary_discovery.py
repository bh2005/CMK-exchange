#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import BooleanChoice, DefaultValue, DictElement, Dictionary
from cmk.rulesets.v1.rule_specs import DiscoveryParameters, Topic


def _form() -> Dictionary:
    return Dictionary(
        title=Title("Infoblox fan summary"),
        help_text=Help(
            "Creates one service 'Fan Summary' that condenses all 'Node service fanN' services "
            "of an Infoblox appliance. Typically combined with a 'Disabled services' rule for the "
            "individual fan services."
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


rule_spec_infoblox_fan_summary_discovery = DiscoveryParameters(
    name="infoblox_fan_summary_discovery",
    title=Title("Infoblox fan summary (one service per host)"),
    topic=Topic.NETWORKING,
    parameter_form=_form,
)
