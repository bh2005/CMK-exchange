#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# License: GNU General Public License v2
# Inventory UI (display hints) for the ExtremeCloudIQ inventory tables.
# Creates the table views (and the matching search views) for extreme.ap_bssids.

from cmk.inventory_ui.v1_unstable import Node, Table, TextField, Title, View

node_extreme = Node(
    name="extreme",
    path=["extreme"],
    title=Title("Extreme"),
)

node_extreme_ap_bssids = Node(
    name="extreme_ap_bssids",
    path=["extreme", "ap_bssids"],
    title=Title("AP BSSIDs"),
    table=Table(
        view=View(name="invextremeapbssids", title=Title("AP BSSIDs")),
        columns={
            "ssid": TextField(Title("SSID")),
            "bssid": TextField(Title("BSSID")),
            "frequency": TextField(Title("Frequency")),
            "radio_name": TextField(Title("Radio")),
            "hostname": TextField(Title("AP name")),
            "device_id": TextField(Title("Device ID")),
            "bssid_key": TextField(Title("Key")),
        },
    ),
)
