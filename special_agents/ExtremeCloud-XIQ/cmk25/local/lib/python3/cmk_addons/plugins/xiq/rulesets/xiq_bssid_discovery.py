#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Discovery rule: which SSIDs / bands get a "XIQ BSSID <SSID> <band>" service.

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    DefaultValue,
    DictElement,
    Dictionary,
    List,
    MultipleChoice,
    MultipleChoiceElement,
    String,
)
from cmk.rulesets.v1.rule_specs import DiscoveryParameters, Topic


def _parameter_form() -> Dictionary:
    return Dictionary(
        title=Title("XIQ BSSID discovery"),
        help_text=Help(
            "Selects which SSIDs and radio bands of an ExtremeCloudIQ access point are "
            "discovered as service 'XIQ BSSID <SSID> <band>' (shows the BSSID/MAC). "
            "Without a matching rule no such services are created."
        ),
        elements={
            "bands": DictElement(
                required=True,
                parameter_form=MultipleChoice(
                    title=Title("Bands"),
                    help_text=Help("Only these radio bands are discovered."),
                    elements=[
                        MultipleChoiceElement(name="band_2_4", title=Title("2.4 GHz")),
                        MultipleChoiceElement(name="band_5", title=Title("5 GHz")),
                        MultipleChoiceElement(name="band_6", title=Title("6 GHz")),
                    ],
                    prefill=DefaultValue(["band_2_4", "band_5"]),
                ),
            ),
            "ssids": DictElement(
                required=False,
                parameter_form=List(
                    title=Title("SSIDs (patterns)"),
                    help_text=Help(
                        "Case-insensitive patterns with wildcards (* and ?), e.g. 'KplusS-*'. "
                        "Leave the list empty to match all SSIDs."
                    ),
                    element_template=String(),
                ),
            ),
        },
    )


rule_spec_xiq_bssid_discovery = DiscoveryParameters(
    name="xiq_bssid_discovery",
    title=Title("XIQ BSSID discovery (SSID and band selection)"),
    topic=Topic.NETWORKING,
    parameter_form=_parameter_form,
)
