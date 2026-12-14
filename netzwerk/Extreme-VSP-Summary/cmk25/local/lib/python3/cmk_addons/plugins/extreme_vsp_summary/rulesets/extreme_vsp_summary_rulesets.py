#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Rulesets for the Extreme VSP "Temperature Summary" and "Fan Summary" services

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    BooleanChoice,
    DefaultValue,
    DictElement,
    Dictionary,
    Float,
    Integer,
    LevelDirection,
    SimpleLevels,
)
from cmk.rulesets.v1.rule_specs import CheckParameters, DiscoveryParameters, HostCondition, Topic


def _discovery_form(what: str, single: str):
    def _form() -> Dictionary:
        return Dictionary(
            title=Title(f"Extreme VSP {what} summary"),
            help_text=Help(
                f"Creates one service '{what.capitalize()} Summary' that condenses all "
                f"'{single}' services. Typically combined with a 'Disabled services' rule "
                "for the individual services."
            ),
            elements={
                "enabled": DictElement(
                    required=True,
                    parameter_form=BooleanChoice(
                        title=Title(f"Discover {what} summary"), prefill=DefaultValue(True)
                    ),
                ),
            },
        )

    return _form


def _temp_levels_form() -> Dictionary:
    return Dictionary(
        title=Title("Extreme VSP temperature summary"),
        elements={
            "levels_upper": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Upper levels for the highest temperature"),
                    form_spec_template=Float(unit_symbol="°C"),
                    level_direction=LevelDirection.UPPER,
                    prefill_fixed_levels=DefaultValue((50.0, 60.0)),
                ),
            ),
        },
    )


def _fan_levels_form() -> Dictionary:
    return Dictionary(
        title=Title("Extreme VSP fan summary"),
        help_text=Help(
            "Without a rule the worst fan state determines the service state (down = CRIT)."
        ),
        elements={
            "levels_not_ok": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Levels for the number of fans not up"),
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
                    prefill_fixed_levels=DefaultValue((2000, 1000)),
                ),
            ),
        },
    )


rule_spec_extreme_vsp_temperature_summary_discovery = DiscoveryParameters(
    name="extreme_vsp_temperature_summary_discovery",
    title=Title("Extreme VSP temperature summary (one service per host)"),
    topic=Topic.NETWORKING,
    parameter_form=_discovery_form("temperature", "VSP Switch ... Temperature"),
)
rule_spec_extreme_vsp_fan_summary_discovery = DiscoveryParameters(
    name="extreme_vsp_fan_summary_discovery",
    title=Title("Extreme VSP fan summary (one service per host)"),
    topic=Topic.NETWORKING,
    parameter_form=_discovery_form("fan", "VSP Switch Fan ..."),
)
rule_spec_extreme_vsp_temperature_summary = CheckParameters(
    name="extreme_vsp_temperature_summary",
    title=Title("Extreme VSP temperature summary levels"),
    topic=Topic.NETWORKING,
    parameter_form=_temp_levels_form,
    condition=HostCondition(),
)
rule_spec_extreme_vsp_fan_summary = CheckParameters(
    name="extreme_vsp_fan_summary",
    title=Title("Extreme VSP fan summary levels"),
    topic=Topic.NETWORKING,
    parameter_form=_fan_levels_form,
    condition=HostCondition(),
)
