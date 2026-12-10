#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Notification parameters for notification script "ticket_system" (Checkmk 2.5, Ruleset API v1)

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    BooleanChoice,
    DefaultValue,
    DictElement,
    Dictionary,
    SingleChoice,
    SingleChoiceElement,
)
from cmk.rulesets.v1.rule_specs import NotificationParameters, Topic


def _form() -> Dictionary:
    return Dictionary(
        title=Title("Ticket System"),
        help_text=Help(
            "Automatically create, update, and close tickets based on host and service states. "
            "Tickets are stored in a local SQLite database and shown in the Ticket System dashboard."
        ),
        elements={
            "auto_close": DictElement(
                required=True,
                parameter_form=BooleanChoice(
                    title=Title("Auto-close tickets on recovery"),
                    label=Title("Automatically close tickets when service returns to OK"),
                    prefill=DefaultValue(True),
                ),
            ),
            "create_on_warning": DictElement(
                required=True,
                parameter_form=BooleanChoice(
                    title=Title("Create tickets for WARNING states"),
                    label=Title("Create tickets not only for CRITICAL but also for WARNING states"),
                    prefill=DefaultValue(True),
                ),
            ),
            "priority_mapping": DictElement(
                required=False,
                parameter_form=SingleChoice(
                    title=Title("Priority assignment"),
                    help_text=Help("'Automatic' uses detection based on service names and states."),
                    elements=[
                        SingleChoiceElement(name="auto", title=Title("Automatic (based on state and service type)")),
                        SingleChoiceElement(name="critical_only", title=Title("Critical priority for CRITICAL states only")),
                        SingleChoiceElement(name="high_all", title=Title("High priority for all problem states")),
                    ],
                    prefill=DefaultValue("auto"),
                ),
            ),
            "reopen_on_recurrence": DictElement(
                required=False,
                parameter_form=BooleanChoice(
                    title=Title("Reopen closed tickets"),
                    label=Title("Reopen previously closed tickets if the problem recurs"),
                    prefill=DefaultValue(True),
                ),
            ),
        },
    )


rule_spec_ticket_system_notification = NotificationParameters(
    name="ticket_system",
    title=Title("Ticket System"),
    topic=Topic.NOTIFICATIONS,
    parameter_form=_form,
)
