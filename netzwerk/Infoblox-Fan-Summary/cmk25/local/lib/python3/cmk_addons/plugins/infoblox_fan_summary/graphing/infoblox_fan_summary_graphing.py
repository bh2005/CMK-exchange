#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Metrics and graph for the Infoblox "Fan Summary" service

from cmk.graphing.v1 import Title, graphs, metrics

UNIT_NUMBER = metrics.Unit(metrics.DecimalNotation(""))
UNIT_RPM = metrics.Unit(metrics.DecimalNotation("RPM"))

metric_ib_fans_not_ok = metrics.Metric(
    name="ib_fans_not_ok",
    title=Title("Fans not working"),
    unit=UNIT_NUMBER,
    color=metrics.Color.RED,
)

metric_ib_fan_rpm_min = metrics.Metric(
    name="ib_fan_rpm_min",
    title=Title("Slowest fan"),
    unit=UNIT_RPM,
    color=metrics.Color.LIGHT_BLUE,
)

metric_ib_fan_rpm_max = metrics.Metric(
    name="ib_fan_rpm_max",
    title=Title("Fastest fan"),
    unit=UNIT_RPM,
    color=metrics.Color.DARK_BLUE,
)

graph_infoblox_fan_rpm = graphs.Graph(
    name="infoblox_fan_rpm",
    title=Title("Fan speed (slowest / fastest)"),
    simple_lines=["ib_fan_rpm_min", "ib_fan_rpm_max"],
    minimal_range=graphs.MinimalRange(0, 12000),
)

graph_infoblox_fans_not_ok = graphs.Graph(
    name="infoblox_fans_not_ok",
    title=Title("Fans not working"),
    simple_lines=["ib_fans_not_ok"],
    minimal_range=graphs.MinimalRange(0, 1),
)
