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
from cmk.rulesets.v1 import Help, Label, Title
from cmk.rulesets.v1.form_specs import (
    BooleanChoice,
    CascadingSingleChoice,
    CascadingSingleChoiceElement,
    DefaultValue,
    DictElement,
    DictGroup,
    Dictionary,
    FieldSize,
    FixedValue,
    InputHint,
    List,
    Password,
    SingleChoice,
    SingleChoiceElement,
    String,
    validators,
    migrate_to_password,
)
from cmk.rulesets.v1.rule_specs import (
    Topic,
    SpecialAgent,
)

def _migrate_service_names(value: object) -> list[str]:
    if isinstance(value, str):
        return [value] if value else []
    if isinstance(value, list):
        return [str(name) for name in value if str(name)]
    return []


def _migrate_path_check_params(value: object) -> object:
    if not isinstance(value, dict):
        return value

    migrated = dict(value)
    migrated["auth_type"] = ("none", None)

    services = migrated.get("services")
    if isinstance(services, list):
        migrated["services"] = [
            {key: service_value for key, service_value in service.items() if key != "auth_type"}
            if isinstance(service, dict)
            else service
            for service in services
        ]

    return migrated


def _auth_type_element() -> DictElement:
    return DictElement(
        parameter_form=CascadingSingleChoice(
            title=Title("Authentifizierung"),
            elements=(
                CascadingSingleChoiceElement(
                    name="none",
                    title=Title("Keine"),
                    parameter_form=FixedValue(
                        title=Title("Keine"),
                        value=None,
                    ),
                ),
                CascadingSingleChoiceElement(
                    name="basic",
                    title=Title("Basic"),
                    parameter_form=Dictionary(
                        elements={
                            "username": DictElement(
                                parameter_form=String(
                                    title=Title("Benutzername"),
                                    help_text=Help("Erforderlich fuer Basic Auth"),
                                ),
                                required=True,
                            ),
                            "password": DictElement(
                                parameter_form=Password(
                                    title=Title("Passwort"),
                                    help_text=Help("Erforderlich fuer Basic Auth"),
                                    migrate=migrate_to_password,
                                ),
                                required=True,
                            ),
                        },
                    ),
                ),
                CascadingSingleChoiceElement(
                    name="bearer",
                    title=Title("BearerToken"),
                    parameter_form=Dictionary(
                        elements={
                            "token": DictElement(
                                parameter_form=Password(
                                    title=Title("Bearer Token"),
                                    help_text=Help("Erforderlich für Bearer Token Auth."),
                                    migrate=migrate_to_password,
                                ),
                                required=True,
                            ),
                        },
                    ),
                ),
            ),
            prefill=DefaultValue("none"),
        ),
        required=True,
    )


def _path_check_service_entry() -> Dictionary:
    return Dictionary(
        elements={
            "check_type": DictElement(
                parameter_form=SingleChoice(
                    title=Title("Check Type"),
                    help_text=Help("The type of Check (XML-Path or Json-Path)"),
                    elements=[
                        #SingleChoiceElement(
                        #    name="check_xml",
                        #    title=Title("'XML-Path' Check"),
                        #),
                        SingleChoiceElement(
                            name="check_json",
                            title=Title("'Json-Path' Check"),
                        ),
                    ],
                ),
                required=True,
            ),
            "service_name": DictElement(
                parameter_form=Dictionary(
                    title=Title("Service name"),
                    elements={
                        "prefix": DictElement(
                            group=DictGroup(),
                            parameter_form=SingleChoice(
                                title=Title("Prefix"),
                                help_text=Help(
                                    "The prefix is automatically added to each service to be able to organize it. "
                                    "The prefix is static and will be 'Json-Path' for Json-Path Checks and 'XML-Path' "
                                    "for XML-Path Checks. Alternatively, you may choose not to use the prefix option."
                                ),
                                elements=[
                                    SingleChoiceElement(
                                        name="auto",
                                        title=Title("Use 'Json-Path' or 'XML-Path' as service name prefix"),
                                    ),
                                    SingleChoiceElement(
                                        name="none",
                                        title=Title("Do not use a prefix"),
                                    ),
                                ],
                                prefill=DefaultValue("auto"),
                            ),
                            required=True,
                        ),
                        "name": DictElement(
                            group=DictGroup(),
                            parameter_form=List(
                                title=Title("Names"),
                                help_text=Help(
                                    "The names are the individual parts of the used service names. Choose human readable and unique titles to be able to find your services later in Checkmk."
                                ),
                                element_template=String(
                                    title=Title("Name"),
                                    custom_validate=(validators.LengthInRange(min_value=1),),
                                    prefill=InputHint("My service name"),
                                    macro_support=True,
                                ),
                                migrate=_migrate_service_names,
                                custom_validate=(validators.LengthInRange(min_value=1),),
                            ),
                            required=True,
                        ),
                    },
                ),
                required=True,
            ),
            "url": DictElement(
                parameter_form=String(
                    title=Title("URL"),
                    help_text=Help("Ziel-URL, die abgefragt werden soll."),
                    field_size=FieldSize.LARGE,
                    custom_validate=[
                        validators.Url(
                            [
                                validators.UrlProtocol.HTTP,
                                validators.UrlProtocol.HTTPS,
                            ]
                        ),
                    ],
                ),
                required=True,
            ),
            "request_type": DictElement(
                parameter_form=SingleChoice(
                    title=Title("Request Type"),
                    help_text=Help("The request type of Check (GET or POST request)"),
                    elements=[
                        SingleChoiceElement(
                            name="GET",
                            title=Title("GET-Request"),
                        ),
                        SingleChoiceElement(
                            name="POST",
                            title=Title("POST-Request"),
                        ),
                    ],
                    prefill=DefaultValue("GET"),
                ),
                required=True,
            ),
        },
    )


def _valuespec_special_agents_path_check() -> Dictionary:
    return Dictionary(
        title=Title("Path Check"),
        migrate=_migrate_path_check_params,
        elements={
            "auth_type": _auth_type_element(),
            "no_cert_validation": DictElement(
                parameter_form=BooleanChoice(
                    title=Title("Disable TLS certificate validation"),
                    label=Label("Do not verify the server certificate (insecure)"),
                    help_text=Help(
                        "By default the server certificate of HTTPS endpoints is verified. "
                        "Only enable this for test purposes: credentials and tokens could be "
                        "intercepted by a man-in-the-middle."
                    ),
                    prefill=DefaultValue(False),
                ),
                required=False,
            ),
            "lenient_x509": DictElement(
                parameter_form=BooleanChoice(
                    title=Title("Tolerate missing keyCertSign in intermediate CA"),
                    label=Label("Verify the certificate without the strict X.509 checks of Python 3.13"),
                    help_text=Help(
                        "The certificate chain, trust anchor, validity and host name are still verified. "
                        "Only the additional strict checks are skipped, for example an intermediate CA "
                        "with a path length constraint but without the key usage keyCertSign "
                        "('Path length given without key usage keyCertSign'). Better fix the CA."
                    ),
                    prefill=DefaultValue(False),
                ),
                required=False,
            ),
            "services": DictElement(
                parameter_form=List(
                    title=Title("Services"),
                    help_text=Help("Liste der Services, die über den Special Agent angelegt werden."),
                    element_template=_path_check_service_entry(),
                    custom_validate=(validators.LengthInRange(min_value=1),),
                ),
                required=True,
            ),
        },
    )


rule_spec_path_check_datasource_programs = SpecialAgent(
    name="path_check",
    title=Title("Path Check"),
    topic=Topic.APPLICATIONS,
    parameter_form=_valuespec_special_agents_path_check,
    help_text=Help("Special Agent fuer JSONPath/XMLPath Checks"),
)
