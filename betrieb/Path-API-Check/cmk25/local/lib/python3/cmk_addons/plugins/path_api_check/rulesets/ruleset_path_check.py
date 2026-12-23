#!/usr/bin/env python3
# -*- encoding: utf-8; py-indent-offset: 4 -*-
#   _____  __          __  _____
#  / ____| \ \        / / |  __ \
# | (___    \ \  /\  / /  | |__) |
#  \___ \    \ \/  \/ /   |  _  /
#  ____) |    \  /\  /    | | \ \
# |_____/      \/  \/     |_|  \_\
#
# (c) 2026 SWR
# @author Frank Baier <frank.baier@swr.de>
#
from typing import Literal, Mapping
from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    CascadingSingleChoice,
    CascadingSingleChoiceElement,
    DefaultValue,
    DictElement,
    DictGroup,
    Dictionary,
    FixedValue,
    Float,
    InputHint,
    Integer,
    LevelDirection,
    LevelsType,
    MatchingScope,
    RegularExpression,
    ServiceState,
    SimpleLevels,
    String,
    validators,
)


def string_comparison() -> Mapping[str, DictElement]:
    return {
        "string_expected": DictElement(
            parameter_form=RegularExpression(
                title=Title("Matching string (regex)"),
                predefined_help_text=MatchingScope.FULL,
            ),
            required=True,
        ),
        "state_string_match": DictElement(
            group=DictGroup(),
            parameter_form=ServiceState(
                title=Title("Status bei Match"),
                prefill=DefaultValue(ServiceState.OK),
            ),
            required=True,
        ),
        "state_string_not_match": DictElement(
            group=DictGroup(),
            parameter_form=ServiceState(
                title=Title("Status bei Not-Match"),
                prefill=DefaultValue(ServiceState.CRIT),
            ),
            required=True,
        ),
    }


def alternative_string_comparison() -> Mapping[str, DictElement]:
    return {
        "string_ok": DictElement(
            parameter_form=RegularExpression(
                title=Title("Matching string OK (regex)"),
                predefined_help_text=MatchingScope.FULL,
            ),
            required=False,
        ),
        "string_warn": DictElement(
            parameter_form=RegularExpression(
                title=Title("Matching string WARN (regex)"),
                predefined_help_text=MatchingScope.FULL,
            ),
            required=False,
        ),
        "string_crit": DictElement(
            parameter_form=RegularExpression(
                title=Title("Matching string CRIT (regex)"),
                predefined_help_text=MatchingScope.FULL,
            ),
            required=False,
        ),
    }


def levels_upper(numeric_type: Literal["Integer", "Float"]) -> DictElement:
    form_spec_template = (
        Integer(title=Title("Level value upper"))
        if numeric_type == "Integer"
        else Float(title=Title("Level value upper"))
    )
    fixed_levels_hint = (100, 150) if numeric_type == "Integer" else (100.0, 150.0)
    return DictElement(
        required=False,
        parameter_form=SimpleLevels(
            title=Title("Levels upper"),
            help_text=Help(
                "Optional upper WARN/CRIT levels for the processed value. "
                "The levels are evaluated after optional calculation and type conversion. "
                "Leave this disabled to create output without WARN/CRIT thresholds."
            ),
            form_spec_template=form_spec_template,
            level_direction=LevelDirection.UPPER,
            prefill_levels_type=DefaultValue(LevelsType.NONE),
            prefill_fixed_levels=InputHint(fixed_levels_hint),
        ),
    )


def levels_lower(numeric_type: Literal["Integer", "Float"]) -> DictElement:
    form_spec_template = (
        Integer(title=Title("Level value lower"))
        if numeric_type == "Integer"
        else Float(title=Title("Level value lower"))
    )
    fixed_levels_hint = (100, 50) if numeric_type == "Integer" else (100.0, 50.0)
    return DictElement(
        required=False,
        parameter_form=SimpleLevels(
            title=Title("Levels lower"),
            help_text=Help(
                "Optional lower WARN/CRIT levels for the processed value. "
                "The levels are evaluated after optional calculation and type conversion. "
                "Leave this disabled to create output without WARN/CRIT thresholds."
            ),
            form_spec_template=form_spec_template,
            level_direction=LevelDirection.LOWER,
            prefill_levels_type=DefaultValue(LevelsType.NONE),
            prefill_fixed_levels=InputHint(fixed_levels_hint),
        ),
    )


def metric_creation():
    return DictElement(
        required=False,
        parameter_form=String(
            title=Title("Metric id"),
            help_text=Help(
                "The name of the metric is the primary identifier under which the metric is stored in the system"
                " (Only lowercase characters, digits and underscores are allowed)."
            ),
            custom_validate=(
                validators.MatchRegex(r"^[a-z_][a-z0-9_]*$"),),
            prefill=InputHint("uptime"),
        ),
    )


def calculation_element() -> DictElement:
    return DictElement(
        required=False,
        parameter_form=String(
            title=Title("Calculation"),
            help_text=Help(
                "Optional calculation after reading the numeric value. Use the variable "
                "'value', for example: value/1024/1024"
            ),
            custom_validate=(
                validators.MatchRegex(
                    r"^\s*(?:value|\d+(?:\.\d+)?|[+\-*/()])(?:\s*(?:value|\d+(?:\.\d+)?|[+\-*/()]))*\s*$"
                ),
            ),
            prefill=InputHint("value/1024/1024"),
        ),
    )


def render_format_element(default: str) -> DictElement:
    return DictElement(
        required=True,
        parameter_form=String(
            title=Title("Render format"),
            help_text=Help(
                "Optional printf-style render format for the numeric value. "
                "Only the numeric format string is configured, for example: %.1f"
            ),
            custom_validate=(
                validators.MatchRegex(r"^%(?:\.\d+)?f(?:\s+\S+)?$"),
            ),
            prefill=DefaultValue(default),
        ),
    )


def render_function_element(render_format: str) -> DictElement:
    return DictElement(
        required=False,
        parameter_form=CascadingSingleChoice(
            title=Title("Render function"),
            elements=(
                CascadingSingleChoiceElement(
                    name="render_date",
                    title=Title("render.date"),
                    parameter_form=FixedValue(
                        value="render_date",
                    ),
                ),
                CascadingSingleChoiceElement(
                    name="render_timespan",
                    title=Title("render.timespan"),
                    parameter_form=FixedValue(
                        value="render_timespan",
                    ),
                ),
                CascadingSingleChoiceElement(
                    name="render_disksize",
                    title=Title("render.disksize"),
                    parameter_form=FixedValue(
                        value="render_disksize",
                    ),
                ),
                CascadingSingleChoiceElement(
                    name="render_filesize",
                    title=Title("render.filesize"),
                    parameter_form=FixedValue(
                        value="render_filesize",
                    ),
                ),
                CascadingSingleChoiceElement(
                    name="render_bytes",
                    title=Title("render.bytes"),
                    parameter_form=FixedValue(
                        value="render_bytes",
                    ),
                ),
                CascadingSingleChoiceElement(
                    name="render_iobandwidth",
                    title=Title("render.iobandwidth"),
                    parameter_form=FixedValue(
                        value="render_iobandwidth",
                    ),
                ),
                CascadingSingleChoiceElement(
                    name="render_percent",
                    title=Title("render.percent"),
                    parameter_form=FixedValue(
                        value="render_percent",
                    ),
                ),
                CascadingSingleChoiceElement(
                    name="render_format",
                    title=Title("render format only"),
                    parameter_form=Dictionary(
                        elements={
                            "render_format": render_format_element(render_format),
                        },
                    ),
                ),

            ),
        ),
    )


def _parameter_valuespec_path_check() -> DictElement:
    return DictElement(
        required=True,
        parameter_form=CascadingSingleChoice(
            title=Title("Return value type"),
            elements=(
                CascadingSingleChoiceElement(
                    name="string",
                    title=Title("String"),
                    parameter_form=Dictionary(
                        elements={
                            "comparison": DictElement(
                                required=False,
                                parameter_form=Dictionary(
                                    title=Title("Comparison"),
                                    elements=string_comparison(),
                                ),
                            ),
                        },
                    ),
                ),
                CascadingSingleChoiceElement(
                    name="string_alternative",
                    title=Title("String (alternative)"),
                    parameter_form=Dictionary(
                        elements={
                            "comparison": DictElement(
                                required=False,
                                parameter_form=Dictionary(
                                    title=Title("Comparison"),
                                    help_text=Help("Alternative comparison options for string checks."
                                                   "The match order is OK -> WARN -> CRIT. "
                                                   "Disabling an Option will ignore the field." ),
                                    elements=alternative_string_comparison(),
                                ),
                            ),
                        },
                    ),
                ),
                CascadingSingleChoiceElement(
                    name="integer",
                    title=Title("Integer"),
                    parameter_form=Dictionary(
                        elements={
                            "calculation": calculation_element(),
                            "render_function": render_function_element("%.0f"),
                            "metric": metric_creation(),
                            "levels_lower": levels_lower("Integer"),
                            "levels_upper": levels_upper("Integer"),
                        },
                    ),
                ),
                CascadingSingleChoiceElement(
                    name="float",
                    title=Title("Float"),
                    parameter_form=Dictionary(
                        elements={
                            "calculation": calculation_element(),
                            "render_function": render_function_element("%.1f"),
                            "metric": metric_creation(),
                            "levels_lower": levels_lower("Float"),
                            "levels_upper": levels_upper("Float"),
                        },
                    ),
                ),
                CascadingSingleChoiceElement(
                    name="count",
                    title=Title("Count Elements"),
                    parameter_form=Dictionary(
                        elements={
                            "calculation": calculation_element(),
                            "render_function": render_function_element("%.0f"),
                            "metric": metric_creation(),
                            "levels_lower": levels_lower("Integer"),
                            "levels_upper": levels_upper("Integer"),
                        },
                    ),
                ),
            ),
        ),
    )
