# SNMP-basierte Checks entwickeln – Guideline & Template

**(Checkmk 2.4 / 2.5 – Stand Dezember 2026)**

Dieses Dokument ist eine praxisorientierte Anleitung, um **moderne, saubere SNMP-Checks** mit der **agent-based API v2** zu schreiben.
Es enthält ein Minimal-Template, Best Practices, häufige Stolpersteine und das passende Regelwerk.
Ältere Checks mit der API `v1` stehen am Ende im Abschnitt zur Migration.

## 1. Warum dieses Template?

Das gezeigte Muster nutzt die aktuelle API (`cmk.agent_based.v2`) und wird von den neueren Checks in Checkmk so verwendet.

**Vorteile gegenüber älteren Ansätzen:**

- saubere Trennung: Parser → Discovery → Check
- Schwellwerte mit `check_levels()` statt eigener Vergleichslogik
- `get_rate()` mit dem `value_store` (keine manuellen Zeitstempel)
- robust gegen fehlende OIDs und unvollständige Tabellen
- MKP-fähig und update-sicher

## 2. Datei-Ort & Namenskonvention

Plugins liegen in einem eigenen Verzeichnis unter `cmk_addons`, nicht unter `cmk/gui`:

```text
~/local/lib/python3/cmk_addons/plugins/<pluginname>/
├── agent_based/
│   └── snmp_<name>.py      Section + Check-Plugin
└── rulesets/
    └── <name>_levels.py    Regel für Schwellwerte
```

Das gilt ab Checkmk 2.4 und für 2.5. Das alte Verzeichnis `~/local/lib/python3/cmk/base/plugins/agent_based/` wird nur noch von Checks der API `v1` genutzt (siehe Migration).

**Empfohlenes Dateinamen-Schema:**

- `snmp_<hersteller>_<funktion>.py` → z. B. `snmp_cisco_cpu.py`, `snmp_extreme_poe.py`
- `snmp_<mib-name>.py` → z. B. `snmp_if64.py`, `snmp_entity.py`
- Für sehr spezifische Checks: `snmp_<hersteller>_<modell>_<funktion>.py`

## 3. Vollständiges Minimal-Template (API v2)

Datei: `agent_based/snmp_my_device_stats.py`

```python
#!/usr/bin/env python3
"""SNMP-Check: Mein Gerät – Beispiel-Template"""

import time
from collections.abc import Mapping
from typing import Any

from cmk.agent_based.v2 import (
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    GetRateError,
    Result,
    Service,
    SNMPSection,
    SNMPTree,
    State,
    StringTable,
    check_levels,
    contains,
    get_rate,
    get_value_store,
    render,
)

Section = Mapping[str, Mapping[str, float]]


# ────────────────────────────────────────────────
# 1. PARSER – Rohdaten in ein Dictionary umwandeln
# ────────────────────────────────────────────────
def parse_my_device_stats(string_table: StringTable) -> Section:
    """
    string_table ist eine Liste von Zeilen aus dem SNMP-Walk.
    Ergebnis: {item: {"value": ..., "counter": ...}}
    """
    parsed: dict[str, dict[str, float]] = {}
    for line in string_table:
        if len(line) < 3:
            continue
        item, value_str, counter_str = line
        try:
            parsed[item.strip()] = {
                "value": float(value_str),
                "counter": int(counter_str),
            }
        except (ValueError, TypeError):
            continue  # ungültige Zeile ignorieren
    return parsed


# ────────────────────────────────────────────────
# 2. SNMP SECTION – Welche OIDs holen wir?
# ────────────────────────────────────────────────
snmp_section_my_device_stats = SNMPSection(
    name="my_device_stats",
    parse_function=parse_my_device_stats,
    fetch=SNMPTree(
        base=".1.3.6.1.4.1.12345.1.2.3",  # Beispiel-Enterprise-OID
        oids=[
            "1",  # Spalte 1: Item-Name / Index
            "2",  # Spalte 2: Gauge-Wert (z. B. CPU %)
            "3",  # Spalte 3: Counter (z. B. Fehler seit Boot)
        ],
    ),
    detect=contains(".1.3.6.1.2.1.1.1.0", "MyDevice"),  # sysDescr prüfen
)


# ────────────────────────────────────────────────
# 3. DISCOVERY – Services erzeugen
# ────────────────────────────────────────────────
def discover_my_device_stats(section: Section) -> DiscoveryResult:
    for item in section:
        yield Service(item=item)


# ────────────────────────────────────────────────
# 4. CHECK – eigentliche Logik
# ────────────────────────────────────────────────
def check_my_device_stats(
    item: str, params: Mapping[str, Any], section: Section
) -> CheckResult:
    data = section.get(item)
    if data is None:
        return  # Item verschwunden → Checkmk meldet "Item not found"

    # A) Gauge mit Schwellwerten aus der Regel
    yield from check_levels(
        data["value"],
        levels_upper=params["levels"],
        metric_name="usage_percent",
        render_func=render.percent,
        label="Value",
    )

    # B) Rate (z. B. Fehler pro Sekunde)
    try:
        rate = get_rate(
            get_value_store(),
            f"{item}.counter",  # Key pro Item, sonst Konflikte
            time.time(),
            data["counter"],
        )
    except GetRateError:
        # erster Lauf: noch kein Referenzwert
        yield Result(state=State.OK, summary="Rate: wird initialisiert")
        return
    yield from check_levels(
        rate,
        levels_upper=params["rate_levels"],
        metric_name="error_rate",
        render_func=lambda v: f"{v:.2f}/s",
        label="Rate",
    )


# ────────────────────────────────────────────────
# 5. CHECK PLUGIN – Verknüpfung Discovery + Check
# ────────────────────────────────────────────────
check_plugin_my_device_stats = CheckPlugin(
    name="my_device_stats",
    service_name="Device Stats %s",
    discovery_function=discover_my_device_stats,
    check_function=check_my_device_stats,
    check_default_parameters={
        "levels": ("fixed", (80.0, 90.0)),
        "rate_levels": ("no_levels", None),
    },
    check_ruleset_name="my_device_stats_levels",
)
```

Wichtig: Die Variablen müssen mit `snmp_section_` und `check_plugin_` beginnen. Daran findet Checkmk die Objekte beim Laden.

## 4. Schnell-Übersicht: Wichtigste Funktionen

| Funktion / Konzept | Bedeutung | Häufiger Fehler |
|---|---|---|
| `parse_…(string_table)` | Wandelt die SNMP-Tabelle in ein Python-Dict um | Zu wenig Fehlerbehandlung |
| `discover_…(section)` | Erzeugt Services (meist `yield Service(item=…)`) | Keine Filterung |
| `check_…(item, params, section)` | Kern-Logik: Zustand und Metriken | Item fehlt → Exception statt `return` |
| `check_levels(…)` | Bewertet einen Wert gegen die Schwellen und erzeugt Result + Metric | Regel-Parameter nicht als `levels_upper=` übergeben |
| `get_rate(value_store, key, time, value)` | Berechnet die Rate pro Sekunde | Key nicht item-spezifisch |
| `SNMPSection` | Definiert OIDs, Detection und Parser | Falsche Basis-OID |
| `CheckPlugin` | Verknüpft Name, Discovery und Check | Variablenname ohne Präfix `check_plugin_` |

## 5. Regelwerk für die Schwellwerte

Datei: `rulesets/my_device_stats_levels.py`

```python
#!/usr/bin/env python3
from cmk.rulesets.v1 import Title
from cmk.rulesets.v1.form_specs import (
    DefaultValue,
    DictElement,
    Dictionary,
    Float,
    LevelDirection,
    SimpleLevels,
)
from cmk.rulesets.v1.rule_specs import CheckParameters, HostAndItemCondition, Topic


def _parameter_form() -> Dictionary:
    return Dictionary(
        title=Title("My Device Stats Thresholds"),
        elements={
            "levels": DictElement(
                required=True,
                parameter_form=SimpleLevels(
                    title=Title("Usage levels (percent)"),
                    form_spec_template=Float(),
                    level_direction=LevelDirection.UPPER,
                    prefill_fixed_levels=DefaultValue((80.0, 90.0)),
                ),
            ),
            "rate_levels": DictElement(
                required=True,
                parameter_form=SimpleLevels(
                    title=Title("Error rate levels (per second)"),
                    form_spec_template=Float(),
                    level_direction=LevelDirection.UPPER,
                    prefill_fixed_levels=DefaultValue((5.0, 10.0)),
                ),
            ),
        },
    )


rule_spec_my_device_stats_levels = CheckParameters(
    name="my_device_stats_levels",
    title=Title("My Device Stats Levels"),
    topic=Topic.APPLICATIONS,
    parameter_form=_parameter_form,
    condition=HostAndItemCondition(item_title=Title("Statistic")),
)
```

`SimpleLevels` liefert den Wert in der Form `("fixed", (warn, crit))` oder `("no_levels", None)`. `check_levels()` versteht genau dieses Format, deshalb darf man `params["levels"]` unverändert durchreichen.

## 6. Best Practices & häufige Fehler

| # | Empfehlung / Fehler vermeiden | Warum wichtig? |
|---|---|---|
| 1 | Fehlt das Item in der Section, einfach `return` | Checkmk zeigt dann den Standardtext "Item not found" |
| 2 | Den Key für `get_rate` immer item-spezifisch machen: `f"{item}.counter"` | Sonst falsche Raten bei mehreren Items |
| 3 | Detection mit `contains(…)`, `all_of(…)` oder `any_of(…)` statt nur OID-Existenz | Verhindert Fehlalarme auf falschen Geräten |
| 4 | Metriknamen sprechend und konsistent: `usage_percent`, `error_rate`, `clients_count` | Bessere Graphen |
| 5 | `render.percent()`, `render.bytes()` usw. als `render_func` | Automatische Einheiten in der GUI |
| 6 | Defaults in `check_default_parameters` vollständig angeben | Ohne Regel funktioniert der Check sofort |
| 7 | Rulesetnamen mit Präfix, z. B. `my_device_stats_levels` | Verhindert Namenskonflikte |
| 8 | Nach neuen Dateien den Dienst neu starten (siehe Checkliste) | Sonst meldet Checkmk "Unimplemented check" |

## 7. Schnell-Start-Checkliste

1. Dateien nach `~/local/lib/python3/cmk_addons/plugins/<name>/` kopieren
2. Als Site-User: `omd restart automation-helper`, danach `cmk -O`
3. Host mit SNMPv2/v3 konfigurieren
4. Service Discovery: `cmk -II hostname`
5. Prüfen: `cmk -v --detect-plugins=my_device_stats hostname`

---

## Migration älterer Checks (API v1 → v2)

Checks mit `cmk.agent_based.v1` laufen weiter, sind aber veraltet. Neue Checks sollten sofort mit `v2` beginnen.

### 1. Imports und Registrierung

```python
# v1 (veraltet):
from cmk.agent_based.v1 import register, SNMPTree, contains, Service, Result, State
register.snmp_section(name="my_check", ...)
register.check_plugin(name="my_check", ...)

# v2:
from cmk.agent_based.v2 import SNMPSection, CheckPlugin, SNMPTree, contains, Service, Result, State

snmp_section_my_check = SNMPSection(name="my_check", ...)
check_plugin_my_check = CheckPlugin(name="my_check", ...)
```

### 2. `get_rate` braucht den `value_store`

```python
# alt (in dieser Form nicht mehr gültig):
rate = get_rate(section_name="my_check", key=f"{item}_counter",
                this_time=time.time(), this_val=data["counter"])

# v2:
from cmk.agent_based.v2 import get_rate, get_value_store

rate = get_rate(get_value_store(), f"{item}.counter", time.time(), data["counter"])
```

### 3. Datei-Ort

```text
# v1 (alt):
~/local/lib/python3/cmk/base/plugins/agent_based/

# v2 (MKP-fähig):
~/local/lib/python3/cmk_addons/plugins/<pluginname>/agent_based/my_check.py
```

### 4. Graphing: `color`-Modul entfernt (2.5)

Falls der Check eigene Metriken definiert:

```python
# 2.4 (ALT):
from cmk.graphing.v1 import metrics, color
color=color.GREEN,

# 2.5 (NEU):
from cmk.graphing.v1 import metrics
color=metrics.Color.GREEN,
# GREY → GRAY (Umbenennung!)
```

### 5. Rulesets

`cmk.rulesets.v1` (inkl. `CheckParameters`, `HostAndItemCondition`, `SimpleLevels`) gilt in 2.5 unverändert.

### Checkliste Migration

- [ ] `cmk.agent_based.v1` → `v2`
- [ ] `register.snmp_section(…)` → `SNMPSection(…)` als Variable `snmp_section_<name>`
- [ ] `register.check_plugin(…)` → `CheckPlugin(…)` als Variable `check_plugin_<name>`
- [ ] `get_rate`: `section_name=` → `get_value_store()`
- [ ] Graphing: `color.X` → `metrics.Color.X`, `GREY` → `GRAY`
- [ ] Dateipfad auf `cmk_addons/plugins/<name>/agent_based/` ändern
- [ ] MKP: `version.min_required` auf `"2.5.0p1"` setzen (nur bei Abhängigkeit von 2.5)
