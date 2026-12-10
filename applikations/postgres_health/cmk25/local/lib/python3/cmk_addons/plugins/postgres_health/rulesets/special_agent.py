#!/usr/bin/env python3
"""Regel fuer den Spezialagenten PostgreSQL Health."""
from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    BooleanChoice,
    DefaultValue,
    DictElement,
    Dictionary,
    Password,
    String,
    migrate_to_password,
    validators,
)
from cmk.rulesets.v1.rule_specs import SpecialAgent, Topic


def _form():
    return Dictionary(
        help_text=Help(
            "Fragt einen PostgreSQL-Server vom Checkmk-Server aus ab (psql muss dort installiert sein). "
            "Der Benutzer braucht die Rolle pg_monitor."
        ),
        elements={
            "user": DictElement(required=True, parameter_form=String(
                title=Title("Datenbankbenutzer"), custom_validate=[validators.LengthInRange(min_value=1)])),
            "password": DictElement(required=True, parameter_form=Password(
                title=Title("Passwort"), migrate=migrate_to_password)),
            "host": DictElement(parameter_form=String(
                title=Title("Abweichender Servername"),
                help_text=Help("Ohne Angabe wird die IP-Adresse des Hosts verwendet."))),
            "ports": DictElement(parameter_form=String(
                title=Title("Port(s)"), help_text=Help("Mehrere Instanzen durch Komma trennen."),
                prefill=DefaultValue("5432"))),
            "database": DictElement(parameter_form=String(
                title=Title("Datenbank fuer die Verbindung"), prefill=DefaultValue("postgres"))),
            "sequences": DictElement(parameter_form=BooleanChoice(
                title=Title("Sequenzen aller Datenbanken pruefen"), prefill=DefaultValue(True))),
            "builtin": DictElement(parameter_form=BooleanChoice(
                title=Title("Daten fuer die eingebauten PostgreSQL-Checks liefern"),
                help_text=Help(
                    "Locks, Sessions, Verbindungen, Datenbank-Statistik, Abfragedauer, VACUUM/ANALYZE und "
                    "Verbindungszeit, wie das Agentenplugin mk_postgres. Nicht zusammen mit mk_postgres auf "
                    "demselben Host verwenden."
                ),
                prefill=DefaultValue(True))),
            "bloat": DictElement(parameter_form=BooleanChoice(
                title=Title("Bei den eingebauten Checks auch Bloat abfragen"),
                help_text=Help("Die Abfrage ist bei grossen Datenbanken aufwendig."),
                prefill=DefaultValue(True))),
        },
    )


rule_spec_postgres_health_agent = SpecialAgent(
    name="postgres_health",
    title=Title("PostgreSQL Health"),
    topic=Topic.DATABASES,
    parameter_form=_form,
)
