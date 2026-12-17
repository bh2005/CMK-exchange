#!/usr/bin/env python3
"""Rule for the active check host_off_downtime."""

from cmk.rulesets.v1 import Help, Label, Message, Title
from cmk.rulesets.v1.form_specs import (
    BooleanChoice,
    DefaultValue,
    DictElement,
    Dictionary,
    Integer,
    List,
    MatchingScope,
    Password,
    RegularExpression,
    String,
    TimeMagnitude,
    TimeSpan,
    validators,
)
from cmk.rulesets.v1.rule_specs import ActiveCheck, Topic


def _pairs_element(title: Title, help_text: Help, entry: Title, add: Label) -> List:
    return List(
        title=title,
        help_text=help_text,
        element_template=String(
            title=entry,
            custom_validate=(validators.MatchRegex(r"^[^:\s][^:]*:.*\S$"),),
        ),
        add_element_label=add,
        custom_validate=(validators.LengthInRange(min_value=1),),
    )


def _need_condition(rule: object) -> None:
    if not any(rule.get(key) for key in ("host_regex", "labels", "tags")):
        raise validators.ValidationError(
            Message("Set at least one condition: host name, host labels or host tags.")
        )


def _rule_element() -> Dictionary:
    return Dictionary(
        custom_validate=(_need_condition,),
        help_text=Help(
            "Select the hosts by name, labels and/or tags. All conditions set here must match."
        ),
        elements={
            "host_regex": DictElement(
                parameter_form=RegularExpression(
                    title=Title("Host name contains"),
                    help_text=Help(
                        "Regular expression searched anywhere in the host name, for example "
                        "<tt>-(ws|nb)\\d</tt> or <tt>^lab-</tt>. Case-sensitive, prefix it with "
                        "<tt>(?i)</tt> to ignore the case."
                    ),
                    predefined_help_text=MatchingScope.INFIX,
                    custom_validate=(validators.LengthInRange(min_value=1),),
                ),
            ),
            "labels": DictElement(
                parameter_form=_pairs_element(
                    Title("Host labels"),
                    Help(
                        "The host must have all of these labels, written as <tt>key:value</tt>, "
                        "for example <tt>cmk/os_family:windows</tt>."
                    ),
                    Title("Label (key:value)"),
                    Label("Add label"),
                ),
            ),
            "tags": DictElement(
                parameter_form=_pairs_element(
                    Title("Host tags"),
                    Help(
                        "The host must have all of these tags, written as "
                        "<tt>tag_group_id:tag_id</tt> with the IDs from <i>Setup > Tags</i>, "
                        "for example <tt>criticality:test</tt>."
                    ),
                    Title("Tag (group:tag)"),
                    Label("Add tag"),
                ),
            ),
            "exclude_regex": DictElement(
                parameter_form=RegularExpression(
                    title=Title("Except host names containing"),
                    help_text=Help(
                        "Hosts whose name contains this regular expression are left out, "
                        "even if the first expression matches."
                    ),
                    predefined_help_text=MatchingScope.INFIX,
                ),
            ),
            "min_down": DictElement(
                parameter_form=TimeSpan(
                    title=Title("DOWN for at least"),
                    help_text=Help(
                        "The host must be DOWN (hard state) for this time before it gets the "
                        "downtime. Set the rule <i>Delay host notifications</i> for these hosts "
                        "a bit longer, then a switched off host notifies nobody."
                    ),
                    displayed_magnitudes=[TimeMagnitude.HOUR, TimeMagnitude.MINUTE],
                    prefill=DefaultValue(900.0),
                    custom_validate=(validators.NumberInRange(min_value=60),),
                ),
                required=True,
            ),
            "max_duration": DictElement(
                parameter_form=TimeSpan(
                    title=Title("Length of the downtime"),
                    help_text=Help(
                        "End of the downtime from the time it is set. While the host stays DOWN, "
                        "the check renews it one hour before the end. The limit makes sure no "
                        "endless downtime stays behind if this check is ever removed."
                    ),
                    displayed_magnitudes=[TimeMagnitude.DAY, TimeMagnitude.HOUR],
                    prefill=DefaultValue(604800.0),
                    custom_validate=(validators.NumberInRange(min_value=7200),),
                ),
                required=True,
            ),
            "max_periods": DictElement(
                parameter_form=Integer(
                    title=Title("Give up after this many downtime lengths"),
                    help_text=Help(
                        "A host which stays DOWN longer than this multiple of the downtime length "
                        "is probably defective or removed. It gets no further downtime and shows "
                        "up as a problem again. Example: 3 with a length of 7 days ends the "
                        "downtime 21 days after the host went DOWN. 0 means no limit, without "
                        "this setting 3 applies."
                    ),
                    prefill=DefaultValue(3),
                    custom_validate=(validators.NumberInRange(min_value=0),),
                ),
            ),
            "include_services": DictElement(
                parameter_form=BooleanChoice(
                    label=Label("Put the services of the host into the downtime too"),
                    help_text=Help(
                        "Checkmk already sends no service notifications while the host is DOWN. "
                        "With the services in downtime they also leave the problem views."
                    ),
                    prefill=DefaultValue(True),
                ),
                required=True,
            ),
            "include_unreachable": DictElement(
                parameter_form=BooleanChoice(
                    label=Label("Also when the host is UNREACHABLE"),
                    help_text=Help(
                        "UNREACHABLE means a parent host is down, usually a network problem "
                        "and not a switched off device."
                    ),
                    prefill=DefaultValue(False),
                ),
                required=True,
            ),
            "comment": DictElement(
                parameter_form=String(
                    title=Title("Comment"),
                    help_text=Help(
                        "Text of the downtime comment, default <i>switched off</i>. The comment "
                        "always starts with <tt>host_off_downtime:</tt>, the check uses this to "
                        "recognize its own downtimes."
                    ),
                ),
            ),
        },
    )


def _parameters() -> Dictionary:
    return Dictionary(
        title=Title("Downtime for switched off hosts"),
        help_text=Help(
            "Gives hosts that are switched off on purpose a downtime while they are DOWN and "
            "removes it as soon as they are UP again. Hosts are selected by name, labels or tags. Runs on "
            "the REST API of the site on every check interval. Only downtimes set by this check "
            "are changed. The first rule matching a host name applies."
        ),
        elements={
            "description": DictElement(
                parameter_form=String(
                    title=Title("Service name of this check"),
                    prefill=DefaultValue("Host off downtime"),
                    custom_validate=(validators.LengthInRange(min_value=1),),
                ),
                required=True,
            ),
            "url": DictElement(
                parameter_form=String(
                    title=Title("Checkmk URL"),
                    help_text=Help(
                        "Base URL of the Checkmk site, for example "
                        "<tt>https://monitoring.example.com/mysite</tt>. Without it the local "
                        "site is used."
                    ),
                    field_size=60,
                ),
            ),
            "username": DictElement(
                parameter_form=String(
                    title=Title("Automation user"),
                    help_text=Help(
                        "User for the REST API. It needs to see the hosts and to set and remove "
                        "downtimes on hosts and services."
                    ),
                    prefill=DefaultValue("automation"),
                    custom_validate=(validators.LengthInRange(min_value=1),),
                ),
                required=True,
            ),
            "secret": DictElement(
                parameter_form=Password(title=Title("Automation secret")),
                required=True,
            ),
            "verify_ssl": DictElement(
                parameter_form=BooleanChoice(
                    label=Label("Verify the SSL certificate"),
                    prefill=DefaultValue(True),
                ),
                required=True,
            ),
            "timeout": DictElement(
                parameter_form=TimeSpan(
                    title=Title("Timeout of the REST API requests"),
                    displayed_magnitudes=[TimeMagnitude.MINUTE, TimeMagnitude.SECOND],
                    prefill=DefaultValue(30.0),
                    custom_validate=(validators.NumberInRange(min_value=1),),
                ),
            ),
            "dry_run": DictElement(
                parameter_form=BooleanChoice(
                    label=Label("Dry run: only show what would be done"),
                    help_text=Help("Good for trying out new rules."),
                    prefill=DefaultValue(False),
                ),
            ),
            "rules": DictElement(
                parameter_form=List(
                    title=Title("Rules"),
                    element_template=_rule_element(),
                    add_element_label=Label("Add rule"),
                    custom_validate=(validators.LengthInRange(min_value=1),),
                ),
                required=True,
            ),
        },
    )


rule_spec_host_off_downtime = ActiveCheck(
    title=Title("Downtime for switched off hosts"),
    topic=Topic.GENERAL,
    parameter_form=_parameters,
    name="host_off_downtime",
)
