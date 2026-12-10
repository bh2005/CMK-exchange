#!/usr/bin/env python3
"""Schwellen fuer die PostgreSQL-Health-Checks."""
from cmk.rulesets.v1 import Title
from cmk.rulesets.v1.form_specs import (
    DataSize,
    DefaultValue,
    DictElement,
    Dictionary,
    Float,
    IECMagnitude,
    Integer,
    LevelDirection,
    ServiceState,
    SimpleLevels,
    TimeMagnitude,
    TimeSpan,
)
from cmk.rulesets.v1.rule_specs import CheckParameters, HostAndItemCondition, Topic


def _percent(title: str, warn: float, crit: float) -> DictElement:
    return DictElement(parameter_form=SimpleLevels(
        title=Title(title), level_direction=LevelDirection.UPPER,
        form_spec_template=Float(unit_symbol="%"), prefill_fixed_levels=DefaultValue((warn, crit))))


def _time(title: str, warn: float, crit: float) -> DictElement:
    return DictElement(parameter_form=SimpleLevels(
        title=Title(title), level_direction=LevelDirection.UPPER,
        form_spec_template=TimeSpan(displayed_magnitudes=[
            TimeMagnitude.DAY, TimeMagnitude.HOUR, TimeMagnitude.MINUTE, TimeMagnitude.SECOND]),
        prefill_fixed_levels=DefaultValue((warn, crit))))


def _size(title: str, warn: int, crit: int) -> DictElement:
    return DictElement(parameter_form=SimpleLevels(
        title=Title(title), level_direction=LevelDirection.UPPER,
        form_spec_template=DataSize(displayed_magnitudes=[IECMagnitude.MEBI, IECMagnitude.GIBI]),
        prefill_fixed_levels=DefaultValue((warn, crit))))


def _state(title: str, default: int) -> DictElement:
    return DictElement(parameter_form=ServiceState(title=Title(title), prefill=DefaultValue(default)))


def _rule(name: str, title: str, item_title: str, elements) -> CheckParameters:
    return CheckParameters(
        name=name,
        title=Title(title),
        topic=Topic.DATABASES,
        parameter_form=lambda: Dictionary(elements=elements()),
        condition=HostAndItemCondition(item_title=Title(item_title)),
    )


rule_spec_postgres_health_timesync = _rule(
    "postgres_health_timesync", "PostgreSQL Health: Timesync", "Port",
    lambda: {"offset_s": _time("Abweichung der Datenbank-Uhr", 10.0, 15.0)})

rule_spec_postgres_health_wraparound = _rule(
    "postgres_health_wraparound", "PostgreSQL Health: Wraparound", "Port",
    lambda: {"percent": _percent("Verbrauchter Anteil der Transaction-IDs", 50.0, 70.0)})

rule_spec_postgres_health_replication = _rule(
    "postgres_health_replication", "PostgreSQL Health: Replication", "Port",
    lambda: {
        "lag_s": _time("Verzoegerung", 60.0, 300.0),
        "lag_bytes": _size("Rueckstand", 100 * 1024**2, 1024**3),
        "missing_state": _state("Status, wenn ein bekannter Standby fehlt", 2),
        "role_change_state": _state("Status, wenn sich die Rolle (Primary/Standby) aendert", 1),
    })

rule_spec_postgres_health_slot = _rule(
    "postgres_health_slot", "PostgreSQL Health: Replication slot", "Port/Slot",
    lambda: {
        "retained_bytes": _size("Zurueckgehaltenes WAL", 1024**3, 5 * 1024**3),
        "inactive_state": _state("Status bei inaktivem Slot", 1),
    })

rule_spec_postgres_health_archiver = _rule(
    "postgres_health_archiver", "PostgreSQL Health: WAL archive", "Port",
    lambda: {"ready": DictElement(parameter_form=SimpleLevels(
        title=Title("Wartende WAL-Dateien"), level_direction=LevelDirection.UPPER,
        form_spec_template=Integer(), prefill_fixed_levels=DefaultValue((10, 50))))})

rule_spec_postgres_health_transactions = _rule(
    "postgres_health_transactions", "PostgreSQL Health: Transactions", "Port",
    lambda: {
        "idle_s": _time("Idle in transaction", 300.0, 1800.0),
        "xact_s": _time("Alter einer Transaktion", 3600.0, 14400.0),
        "prepared_s": _time("Alter einer vorbereiteten Transaktion", 600.0, 3600.0),
    })

rule_spec_postgres_health_sequences = _rule(
    "postgres_health_sequences", "PostgreSQL Health: Sequences", "Port",
    lambda: {"percent": _percent("Verbrauchter Anteil der vollsten Sequenz", 75.0, 90.0)})
