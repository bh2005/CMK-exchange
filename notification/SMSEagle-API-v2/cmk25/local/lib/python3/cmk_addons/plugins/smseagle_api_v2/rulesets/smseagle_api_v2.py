#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Notification parameters for the SMSEagle API v2 notification plugin.

The rule spec name must match the file name of the notification script
(local/share/check_mk/notifications/smseagle_api_v2).
"""

from cmk.rulesets.v1 import Help, Label, Title
from cmk.rulesets.v1.form_specs import (
    CascadingSingleChoice,
    CascadingSingleChoiceElement,
    DefaultValue,
    DictElement,
    Dictionary,
    FixedValue,
    Integer,
    MultilineText,
)
from cmk.rulesets.v1.form_specs.validators import NumberInRange
from cmk.rulesets.v1.rule_specs import NotificationParameters, Topic


def _migrate_message_type(value: object) -> tuple[str, object]:
    """Older rules stored a voice ID with the TTS call; it now comes from the gateway profile."""
    if isinstance(value, (tuple, list)) and len(value) == 2:
        if value[0] == "call_tts":
            return ("call_tts", None)
        return (str(value[0]), value[1])
    return ("sms", None)


# Settings that are not shown any more (gateway, token, failover, modem, certificate check):
# they come from the gateway profile in etc/smseagle_api_v2.conf. Rules that still carry them
# stay valid and the notification script keeps honouring them.
_HIDDEN = (
    "gateway_profile",
    "primary_url",
    "primary_token",
    "secondary",
    "modem_no",
    "verify_ssl",
)


def _form() -> Dictionary:
    return Dictionary(
        title=Title("SMSEagle API v2"),
        help_text=Help(
            "Sends notifications through an SMSEagle hardware SMS gateway using API v2: "
            "as SMS, text-to-speech call or WAV file call. The gateway (URL, token, modem, "
            "voice) is configured by the administrator on the server. The recipients are taken "
            "from the pager address of the contact: phone numbers, contacts:<IDs> and "
            "groups:<IDs> of the SMSEagle phonebook, separated by semicolons."
        ),
        ignored_elements=_HIDDEN,
        elements={
            "message_type": DictElement(
                parameter_form=CascadingSingleChoice(
                    title=Title("Message type"),
                    elements=[
                        CascadingSingleChoiceElement(
                            name="sms",
                            title=Title("SMS"),
                            parameter_form=FixedValue(value=None, label=Label("Send an SMS")),
                        ),
                        CascadingSingleChoiceElement(
                            name="call_tts",
                            title=Title("Voice call, text-to-speech"),
                            parameter_form=FixedValue(
                                value=None,
                                label=Label("Read the message out (voice from the gateway profile)"),
                            ),
                        ),
                        CascadingSingleChoiceElement(
                            name="wave",
                            title=Title("Voice call, WAV file"),
                            parameter_form=Integer(
                                title=Title("WAV file ID"),
                                help_text=Help(
                                    "ID of a WAV file stored on the SMSEagle device "
                                    "(Settings > Soundboard). The message text is not read out."
                                ),
                                prefill=DefaultValue(1),
                                custom_validate=(NumberInRange(min_value=1),),
                            ),
                        ),
                    ],
                    prefill=DefaultValue("sms"),
                    migrate=_migrate_message_type,
                ),
                required=True,
            ),
            "message_template": DictElement(
                parameter_form=MultilineText(
                    title=Title("Message template"),
                    help_text=Help(
                        "Text of the SMS or of the TTS call. Leave it out for the default "
                        "'[CRIT] host/service: output', cut to 160 characters. Checkmk "
                        "macros like $HOSTNAME$, $HOSTALIAS$, $HOSTADDRESS$, $HOSTSHORTSTATE$, "
                        "$HOSTOUTPUT$, $SERVICEDESC$, $SERVICESHORTSTATE$, $SERVICEOUTPUT$ and "
                        "$NOTIFICATIONTYPE$ are replaced. For host notifications the service macros carry "
                        "the host data ($SERVICEDESC$ becomes 'Host'). A template is not shortened. "
                        "For a voice call write it like speech, with short sentences and full stops, "
                        "e.g. 'Achtung. . $HOSTNAME$ . $SERVICEDESC$ . ist . $SERVICESHORTSTATE$'."
                    ),
                    monospaced=True,
                    prefill=DefaultValue("[$SERVICESHORTSTATE$] $HOSTNAME$/$SERVICEDESC$: $SERVICEOUTPUT$"),
                ),
            ),
        },
    )


rule_spec_smseagle_api_v2 = NotificationParameters(
    name="smseagle_api_v2",
    title=Title("SMSEagle API v2"),
    topic=Topic.NOTIFICATIONS,
    parameter_form=_form,
)
