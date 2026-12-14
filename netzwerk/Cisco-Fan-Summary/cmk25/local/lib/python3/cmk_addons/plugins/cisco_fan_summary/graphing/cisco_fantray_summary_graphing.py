#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Metrics and graph for the service "Fan Summary" (cisco_fantray_summary)

from cmk.graphing.v1 import Title, graphs, metrics

UNIT_NUMBER = metrics.Unit(metrics.DecimalNotation(""))

metric_fans_ok = metrics.Metric(
    name="fans_ok",
    title=Title("Fans OK"),
    unit=UNIT_NUMBER,
    color=metrics.Color.GREEN,
)

metric_fans_not_ok = metrics.Metric(
    name="fans_not_ok",
    title=Title("Fans not OK"),
    unit=UNIT_NUMBER,
    color=metrics.Color.RED,
)

graph_cisco_fantray_summary = graphs.Graph(
    name="cisco_fantray_summary",
    title=Title("Fans"),
    compound_lines=["fans_ok", "fans_not_ok"],
    minimal_range=graphs.MinimalRange(0, 1),
)
