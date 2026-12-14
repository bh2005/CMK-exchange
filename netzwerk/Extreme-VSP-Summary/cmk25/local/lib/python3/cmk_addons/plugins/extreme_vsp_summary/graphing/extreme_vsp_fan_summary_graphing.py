#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Metrics and graphs for the Extreme VSP "Fan Summary" service

from cmk.graphing.v1 import Title, graphs, metrics

metric_vsp_fans_not_ok = metrics.Metric(
    name="vsp_fans_not_ok",
    title=Title("Fans not up"),
    unit=metrics.Unit(metrics.DecimalNotation("")),
    color=metrics.Color.RED,
)
_RPM = metrics.Unit(metrics.DecimalNotation("RPM"))
metric_vsp_fan_rpm_min = metrics.Metric(
    name="vsp_fan_rpm_min", title=Title("Slowest fan"), unit=_RPM, color=metrics.Color.LIGHT_BLUE
)
metric_vsp_fan_rpm_max = metrics.Metric(
    name="vsp_fan_rpm_max", title=Title("Fastest fan"), unit=_RPM, color=metrics.Color.DARK_BLUE
)

graph_vsp_fan_rpm = graphs.Graph(
    name="vsp_fan_rpm",
    title=Title("Fan speed (slowest / fastest)"),
    simple_lines=["vsp_fan_rpm_min", "vsp_fan_rpm_max"],
    minimal_range=graphs.MinimalRange(0, 12000),
)
graph_vsp_fans_not_ok = graphs.Graph(
    name="vsp_fans_not_ok",
    title=Title("Fans not up"),
    simple_lines=["vsp_fans_not_ok"],
    minimal_range=graphs.MinimalRange(0, 1),
)
