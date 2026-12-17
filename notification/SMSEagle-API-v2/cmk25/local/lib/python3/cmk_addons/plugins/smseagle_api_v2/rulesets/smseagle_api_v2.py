#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Notification parameters for the SMSEagle API v2 notification plugin.

The rule spec name must match the file name of the notification script
(local/share/check_mk/notifications/smseagle_api_v2).
"""

from cmk.rulesets.v1 import Help, Label, Title
from cmk.rulesets.v1.form_specs import (
    BooleanChoice,
    CascadingSingleChoice,
    CascadingSingleChoiceElement,
    DefaultValue,
    DictElement,
    Dictionary,
    FixedValue,
    InputHint,
    Integer,
    MultilineText,
    Password,
    String,
    migrate_to_password,
)
from cmk.rulesets.v1.form_specs.validators import NumberInRange, Url, UrlProtocol
from cmk.rulesets.v1.rule_specs import NotificationParameters, Topic

_URL_VALIDATOR = Url(protocols=[UrlProtocol.HTTP, UrlProtocol.HTTPS])


def _url(title: str, help_text: str) -> String:
    return String(
        title=Title(title),
        help_text=Help(help_text),
        prefill=InputHint("https://smseagle.example.com"),
        custom_validate=(_URL_VALIDATOR,),
    )


def _token(title: str) -> Password:
    return Password(
        title=Title(title),
        help_text=Help(
            "API access token of the SMSEagle device. Create it in the SMSEagle web "
            "interface under Users > Access to API."
        ),
        migrate=migrate_to_password,
    )


def _form() -> Dictionary:
    return Dictionary(
        title=Title("SMSEagle API v2"),
        help_text=Help(
            "Sends notifications through an SMSEagle hardware SMS gateway using API v2: "
            "as SMS, text-to-speech call or WAV file call. The recipients are taken from "
            "the pager address of the contact: phone numbers, contacts:<IDs> and "
            "groups:<IDs> of the SMSEagle phonebook, separated by semicolons."
        ),
        elements={
            "primary_url": DictElement(
                parameter_form=_url("SMSEagle URL", "Base URL of the SMSEagle device."),
                required=True,
            ),
            "primary_token": DictElement(
                parameter_form=_token("Access token"),
                required=True,
            ),
            "secondary": DictElement(
                parameter_form=Dictionary(
                    title=Title("Failover device"),
                    help_text=Help(
                        "Second SMSEagle device. It is used only when the first device "
                        "cannot be reached or rejects the request."
                    ),
                    elements={
                        "url": DictElement(
                            parameter_form=_url("URL", "Base URL of the failover device."),
                            required=True,
                        ),
                        "token": DictElement(
                            parameter_form=_token("Access token"),
                            required=True,
                        ),
                        "modem_no": DictElement(
                            parameter_form=Integer(
                                title=Title("Modem number"),
                                help_text=Help(
                                    "Modem of the failover device. Without this setting the "
                                    "modem number of the first device is used."
                                ),
                                prefill=DefaultValue(1),
                                custom_validate=(NumberInRange(min_value=1, max_value=8),),
                            ),
                        ),
                    },
                ),
            ),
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
                            parameter_form=Integer(
                                title=Title("Voice model ID"),
                                help_text=Help(
                                    "ID of the TTS voice model, see Calls > TTS voice models "
                                    "on the SMSEagle device."
                                ),
                                prefill=DefaultValue(1),
                                custom_validate=(NumberInRange(min_value=1),),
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
                ),
                required=True,
            ),
            "modem_no": DictElement(
                parameter_form=Integer(
                    title=Title("Modem number"),
                    help_text=Help("Modem of the SMSEagle device used for sending."),
                    prefill=DefaultValue(1),
                    custom_validate=(NumberInRange(min_value=1, max_value=8),),
                ),
            ),
            "verify_ssl": DictElement(
                parameter_form=BooleanChoice(
                    title=Title("Certificate verification"),
                    label=Label("Verify the TLS certificate of the SMSEagle device"),
                    help_text=Help(
                        "Switch this off only for devices with a self-signed certificate."
                    ),
                    prefill=DefaultValue(True),
                ),
            ),
            "message_template": DictElement(
                parameter_form=MultilineText(
                    title=Title("Message template"),
                    help_text=Help(
                        "Text of the SMS or of the TTS call. Leave it out for the default "
                        "'[CRIT] host/service: output', cut to 160 characters. Checkmk "
                        "macros like $HOSTNAME$, $HOSTALIAS$, $HOSTADDRESS$, $HOSTSHORTSTATE$, "
                        "$HOSTOUTPUT$, $SERVICEDESC$, $SERVICESHORTSTATE$, $SERVICEOUTPUT$ and "
                        "$NOTIFICATIONTYPE$ are replaced. A template is not shortened."
                    ),
                    monospaced=True,
                    prefill=InputHint("[$SERVICESHORTSTATE$] $HOSTNAME$/$SERVICEDESC$: $SERVICEOUTPUT$"),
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
