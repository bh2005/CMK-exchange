#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import BooleanChoice, DefaultValue, DictElement, Dictionary
from cmk.rulesets.v1.rule_specs import DiscoveryParameters, Topic


def _form() -> Dictionary:
    return Dictionary(
        title=Title("Cisco temperature summary"),
        help_text=Help(
            "Creates one service 'Temperature Summary' that condenses all temperature sensors "
            "of the host (without transceiver sensors). Typically combined with a 'Disabled services' "
            "rule for the individual 'Temperature ...' services."
        ),
        elements={
            "enabled": DictElement(
                required=True,
                parameter_form=BooleanChoice(
                    title=Title("Discover temperature summary"),
                    prefill=DefaultValue(True),
                ),
            ),
        },
    )


rule_spec_cisco_temperature_summary_discovery = DiscoveryParameters(
    name="cisco_temperature_summary_discovery",
    title=Title("Cisco temperature summary (one service per host)"),
    topic=Topic.NETWORKING,
    parameter_form=_form,
)
