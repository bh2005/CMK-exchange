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
from cmk.rulesets.v1 import Title
from cmk.rulesets.v1.form_specs import (
    DefaultValue,
    DictElement,
    Dictionary,
    FieldSize,
    InputHint,
    List,
    SingleChoice,
    SingleChoiceElement,
    String,
    validators,
)
from cmk.rulesets.v1.rule_specs import (
    CheckParameters,
    HostAndItemCondition,
    Topic,
    Help,
)
from .ruleset_path_check import _parameter_valuespec_path_check


def _parameter_valuespec_jsonpath_check() -> Dictionary:
    return Dictionary(
        title=Title("JsonPath Check"),
        elements={
            "http_error_state": DictElement(
                required=False,
                parameter_form=SingleChoice(
                    title=Title("State for HTTP status codes 400 and above"),
                    help_text=Help(
                        "The service gets this state when the endpoint answers with an HTTP error code "
                        "(4xx or 5xx), regardless of the response body. If this option is not set, "
                        "the state is CRIT."
                    ),
                    elements=[
                        SingleChoiceElement(name="crit", title=Title("CRIT")),
                        SingleChoiceElement(name="warn", title=Title("WARN")),
                        SingleChoiceElement(name="ignore", title=Title("Ignore the status code")),
                    ],
                    prefill=DefaultValue("crit"),
                ),
            ),
            "path_elements": DictElement(
                required=True,
                parameter_form=List(
                    title=Title("JsonPath Elements"),
                    help_text=Help("List of path elements to check"),
                    element_template=Dictionary(
                        elements={
                            "name": DictElement(
                                required=True,
                                parameter_form=String(
                                    title=Title("Label name"),
                                    help_text=Help(
                                        "The name of the metric/string label output for the JsonPath expression"
                                    ),
                                    custom_validate=(
                                        validators.LengthInRange(min_value=1),),
                                    prefill=InputHint("Uptime"),
                                ),
                            ),
                            "path_expr": DictElement(
                                parameter_form=String(
                                    title=Title("JsonPath-String"),
                                    field_size=FieldSize.LARGE,
                                ),
                                required=True,
                            ),
                            "value_type": _parameter_valuespec_path_check(),
                        },
                    ),
                ),
            ),
        },
    )


rule_spec_jsonpath_check = CheckParameters(
    name="jsonpath_check",
    title=Title("JsonPath Check"),
    topic=Topic.APPLICATIONS,
    parameter_form=_parameter_valuespec_jsonpath_check,
    condition=HostAndItemCondition(item_title=Title("Service-Name")),
)
