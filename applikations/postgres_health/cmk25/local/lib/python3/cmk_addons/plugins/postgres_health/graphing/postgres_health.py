#!/usr/bin/env python3
"""Metriken und Perf-O-Meter der PostgreSQL-Health-Checks."""
from cmk.graphing.v1 import Title, metrics, perfometers

_PERCENT = metrics.Unit(metrics.DecimalNotation("%"), metrics.AutoPrecision(1))
_SECONDS = metrics.Unit(metrics.TimeNotation())
_BYTES = metrics.Unit(metrics.IECNotation("B"))
_COUNT = metrics.Unit(metrics.DecimalNotation(""), metrics.StrictPrecision(0))

metric_pg_time_offset_seconds = metrics.Metric(
    name="pg_time_offset_seconds", title=Title("Abweichung der Datenbank-Uhr"), unit=_SECONDS, color=metrics.Color.PINK)
metric_pg_wraparound_percent = metrics.Metric(
    name="pg_wraparound_percent", title=Title("Verbrauchte Transaction-IDs"), unit=_PERCENT, color=metrics.Color.ORANGE)
metric_pg_sequence_percent = metrics.Metric(
    name="pg_sequence_percent", title=Title("Vollste Sequenz"), unit=_PERCENT, color=metrics.Color.PURPLE)
metric_pg_replication_lag_seconds = metrics.Metric(
    name="pg_replication_lag_seconds", title=Title("Replikationsverzoegerung"), unit=_SECONDS, color=metrics.Color.BLUE)
metric_pg_replication_lag_bytes = metrics.Metric(
    name="pg_replication_lag_bytes", title=Title("Replikationsrueckstand"), unit=_BYTES, color=metrics.Color.CYAN)
metric_pg_slot_retained_bytes = metrics.Metric(
    name="pg_slot_retained_bytes", title=Title("Vom Slot zurueckgehaltenes WAL"), unit=_BYTES, color=metrics.Color.ORANGE)
metric_pg_wal_ready = metrics.Metric(
    name="pg_wal_ready", title=Title("Wartende WAL-Dateien"), unit=_COUNT, color=metrics.Color.YELLOW)
metric_pg_idle_in_transaction_seconds = metrics.Metric(
    name="pg_idle_in_transaction_seconds", title=Title("Idle in transaction"), unit=_SECONDS, color=metrics.Color.RED)
metric_pg_transaction_seconds = metrics.Metric(
    name="pg_transaction_seconds", title=Title("Aelteste Transaktion"), unit=_SECONDS, color=metrics.Color.BLUE)
metric_pg_prepared_seconds = metrics.Metric(
    name="pg_prepared_seconds", title=Title("Aelteste vorbereitete Transaktion"), unit=_SECONDS, color=metrics.Color.GRAY)

perfometer_pg_wraparound = perfometers.Perfometer(
    name="pg_wraparound_percent",
    focus_range=perfometers.FocusRange(perfometers.Closed(0), perfometers.Closed(100)),
    segments=["pg_wraparound_percent"])
perfometer_pg_sequence = perfometers.Perfometer(
    name="pg_sequence_percent",
    focus_range=perfometers.FocusRange(perfometers.Closed(0), perfometers.Closed(100)),
    segments=["pg_sequence_percent"])
