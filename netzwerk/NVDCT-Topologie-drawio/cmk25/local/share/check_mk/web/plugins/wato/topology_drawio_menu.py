#!/usr/bin/env python3
# Eintrag im Setup-Menü (Bereich "Hosts") für den draw.io-Export.
from cmk.gui.i18n import _
from cmk.gui.type_defs import IconNames, StaticIcon
from cmk.gui.wato._main_module_topics import MainModuleTopicHosts
from cmk.gui.watolib.main_menu import ABCMainModule, MainModuleTopic, main_module_registry


class MainModuleTopologyDrawio(ABCMainModule):
    @property
    def mode_or_url(self) -> str:
        return "topology_drawio.py"

    @property
    def topic(self) -> MainModuleTopic:
        return MainModuleTopicHosts

    @property
    def title(self) -> str:
        return _("NVDCT Topologie-Export (draw.io)")

    @property
    def icon(self) -> StaticIcon:
        return StaticIcon(IconNames.network_services)

    @property
    def permission(self) -> None | str:
        return None

    @property
    def description(self) -> str:
        return _("NVDCT-Netzwerk-Topologie (LLDP) eines Standorts als draw.io-Datei herunterladen.")

    @property
    def sort_index(self) -> int:
        return 90

    @property
    def is_show_more(self) -> bool:
        return False


main_module_registry.register(MainModuleTopologyDrawio)
