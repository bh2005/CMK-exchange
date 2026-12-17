#!/usr/bin/env python3
"""Check parameters for the SMSEagle gateway checks."""

from cmk.rulesets.v1 import Title
from cmk.rulesets.v1.form_specs import (
    DefaultValue,
    DictElement,
    Dictionary,
    Integer,
    LevelDirection,
    Percentage,
    SimpleLevels,
)
from cmk.rulesets.v1.rule_specs import CheckParameters, HostAndItemCondition, HostCondition, Topic


def _modem_form() -> Dictionary:
    return Dictionary(
        elements={
            "signal_lower": DictElement(
                parameter_form=SimpleLevels(
                    title=Title("Lower levels for the signal strength"),
                    level_direction=LevelDirection.LOWER,
                    form_spec_template=Percentage(),
                    prefill_fixed_levels=DefaultValue((30.0, 15.0)),
                )
            )
        }
    )


def _count_levels(title: str, warn: int, crit: int) -> SimpleLevels:
    return SimpleLevels(
        title=Title(title),
        level_direction=LevelDirection.UPPER,
        form_spec_template=Integer(),
        prefill_fixed_levels=DefaultValue((warn, crit)),
    )


def _sms_form() -> Dictionary:
    return Dictionary(
        elements={
            "outbox_upper": DictElement(
                parameter_form=_count_levels("Messages waiting in the outbox", 5, 20)
            ),
            "failed_upper": DictElement(
                parameter_form=_count_levels("Send errors in the last 24 hours", 1, 10)
            ),
        }
    )


rule_spec_smseagle_gw_modem = CheckParameters(
    name="smseagle_gw_modem",
    title=Title("SMSEagle modem"),
    topic=Topic.NETWORKING,
    parameter_form=_modem_form,
    condition=HostAndItemCondition(item_title=Title("Modem number")),
)

rule_spec_smseagle_gw_sms = CheckParameters(
    name="smseagle_gw_sms",
    title=Title("SMSEagle SMS sending"),
    topic=Topic.NETWORKING,
    parameter_form=_sms_form,
    condition=HostCondition(),
)
