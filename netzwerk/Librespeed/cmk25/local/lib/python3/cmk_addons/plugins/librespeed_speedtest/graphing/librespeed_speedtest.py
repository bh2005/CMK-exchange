#!/usr/bin/env python3
"""Metriken, Perfometer und Graphen fuer "LibreSpeed Speedtest"."""
from cmk.graphing.v1 import Title, graphs, metrics, perfometers

UNIT_MBIT = metrics.Unit(metrics.DecimalNotation("Mbit/s"), metrics.StrictPrecision(0))  # kurz, passt ins Perfometer
UNIT_MS = metrics.Unit(metrics.DecimalNotation("ms"))

metric_speedtest_download = metrics.Metric(
    name="speedtest_download", title=Title("Download"), unit=UNIT_MBIT, color=metrics.Color.BLUE)
metric_speedtest_upload = metrics.Metric(
    name="speedtest_upload", title=Title("Upload"), unit=UNIT_MBIT, color=metrics.Color.GREEN)
metric_speedtest_latency = metrics.Metric(
    name="speedtest_latency", title=Title("Latenz"), unit=UNIT_MS, color=metrics.Color.ORANGE)
metric_speedtest_jitter = metrics.Metric(
    name="speedtest_jitter", title=Title("Jitter"), unit=UNIT_MS, color=metrics.Color.YELLOW)
metric_speedtest_loss = metrics.Metric(
    name="speedtest_loss", title=Title("Verlust"), unit=metrics.Unit(metrics.DecimalNotation("%")),
    color=metrics.Color.RED)

_SPEED_RANGE = perfometers.FocusRange(perfometers.Closed(0), perfometers.Open(1000))

# Gestapelt: Download oben, Upload unten
perfometer_librespeed_speedtest = perfometers.Stacked(
    name="librespeed_speedtest",
    upper=perfometers.Perfometer(
        name="librespeed_speedtest_download", focus_range=_SPEED_RANGE, segments=["speedtest_download"]),
    lower=perfometers.Perfometer(
        name="librespeed_speedtest_upload", focus_range=_SPEED_RANGE, segments=["speedtest_upload"]),
)

graph_speedtest_bandwidth = graphs.Graph(
    name="librespeed_speedtest_bandwidth",
    title=Title("LibreSpeed Speedtest - Bandbreite"),
    simple_lines=["speedtest_download", "speedtest_upload"],
)

graph_speedtest_latency = graphs.Graph(
    name="librespeed_speedtest_latency",
    title=Title("LibreSpeed Speedtest - Latenz und Jitter"),
    simple_lines=["speedtest_latency", "speedtest_jitter"],
)
