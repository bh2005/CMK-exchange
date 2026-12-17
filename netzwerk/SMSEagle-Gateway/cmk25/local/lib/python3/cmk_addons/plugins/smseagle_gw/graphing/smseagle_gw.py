#!/usr/bin/env python3
"""Metrics and graphs for the SMSEagle gateway checks."""

from cmk.graphing.v1 import Title
from cmk.graphing.v1.graphs import Graph
from cmk.graphing.v1.metrics import Color, DecimalNotation, Metric, StrictPrecision, Unit
from cmk.graphing.v1.perfometers import Closed, FocusRange, Perfometer

_PERCENT = Unit(DecimalNotation("%"))
_COUNT = Unit(DecimalNotation(""), StrictPrecision(0))

metric_smseagle_signal = Metric(
    name="smseagle_signal", title=Title("Signal strength"), unit=_PERCENT, color=Color.GREEN
)
metric_smseagle_outbox = Metric(
    name="smseagle_outbox", title=Title("Messages in outbox"), unit=_COUNT, color=Color.ORANGE
)
metric_smseagle_failed_24h = Metric(
    name="smseagle_failed_24h", title=Title("Send errors in 24 h"), unit=_COUNT, color=Color.RED
)
metric_smseagle_sent_24h = Metric(
    name="smseagle_sent_24h", title=Title("Messages sent in 24 h"), unit=_COUNT, color=Color.BLUE
)
metric_smseagle_sent_month = Metric(
    name="smseagle_sent_month",
    title=Title("Messages sent in the last month"),
    unit=_COUNT,
    color=Color.PURPLE,
)

graph_smseagle_messages = Graph(
    name="smseagle_messages",
    title=Title("SMS messages"),
    simple_lines=["smseagle_sent_24h", "smseagle_failed_24h", "smseagle_outbox"],
    optional=["smseagle_failed_24h", "smseagle_outbox"],
)

perfometer_smseagle_signal = Perfometer(
    name="smseagle_signal",
    focus_range=FocusRange(Closed(0), Closed(100)),
    segments=["smseagle_signal"],
)
