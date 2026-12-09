#!/usr/bin/env python3
"""Regel "LibreSpeed Speedtest": Schwellen in der GUI (Setup > Services > Service monitoring rules)."""
from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    DefaultValue,
    DictElement,
    Dictionary,
    Float,
    LevelDirection,
    ServiceState,
    SimpleLevels,
)
from cmk.rulesets.v1.rule_specs import CheckParameters, HostCondition, Topic


def _levels(title, help_text, unit, direction, default):
    return DictElement(
        required=False,
        parameter_form=SimpleLevels(
            title=Title(title),
            help_text=Help(help_text),
            form_spec_template=Float(unit_symbol=unit),
            level_direction=direction,
            prefill_fixed_levels=DefaultValue(default),
        ),
    )


def _form() -> Dictionary:
    return Dictionary(
        title=Title("LibreSpeed Speedtest"),
        help_text=Help(
            "Schwellen fuer die alle 5 Minuten gemessene Geschwindigkeit des Standorts zum "
            "LibreSpeed-Server. Download und Upload: Alarm, wenn der Wert zu NIEDRIG ist. "
            "Latenz, Jitter und Verlust: Alarm, wenn der Wert zu HOCH ist. "
            "Ohne Regel wird nur gemessen und grafisch dargestellt."
        ),
        elements={
            "down_mbit": _levels("Download (Untergrenze)", "Gemessener Download in Mbit/s.", "Mbit/s",
                                 LevelDirection.LOWER, (50.0, 20.0)),
            "up_mbit": _levels("Upload (Untergrenze)", "Gemessener Upload in Mbit/s.", "Mbit/s",
                               LevelDirection.LOWER, (20.0, 10.0)),
            "latency_ms": _levels("Latenz (Obergrenze)", "Median aus mehreren Anfragen.", "ms",
                                  LevelDirection.UPPER, (30.0, 80.0)),
            "jitter_ms": _levels("Jitter (Obergrenze)", "Mittlere Schwankung zwischen aufeinanderfolgenden Anfragen.",
                                 "ms", LevelDirection.UPPER, (10.0, 30.0)),
            "loss_pct": _levels("Verlust (Obergrenze)", "Anteil unbeantworteter Anfragen.", "%",
                                LevelDirection.UPPER, (1.0, 5.0)),
            "unreachable_state": DictElement(
                required=False,
                parameter_form=ServiceState(
                    title=Title("Status, wenn der Speedtest-Server nicht erreichbar ist"),
                    help_text=Help("Standard: CRIT. Meist ist dann die Leitung des Standorts gestoert."),
                    prefill=DefaultValue(ServiceState.CRIT),
                ),
            ),
        },
    )


rule_spec_librespeed_speedtest = CheckParameters(
    name="librespeed_speedtest",
    title=Title("LibreSpeed Speedtest"),
    topic=Topic.NETWORKING,
    parameter_form=_form,
    condition=HostCondition(),
)
