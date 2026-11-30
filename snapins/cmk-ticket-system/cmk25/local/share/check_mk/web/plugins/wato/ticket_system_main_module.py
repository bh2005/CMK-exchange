#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CheckMK Ticket System - Main Module Registration

This file registers the Ticket System in the Setup menu under "Events" topic.
Install to: $OMD_ROOT/local/lib/check_mk/gui/plugins/wato/
"""

from cmk.gui.i18n import _
from cmk.gui.type_defs import IconNames, StaticIcon
from cmk.gui.watolib.main_menu import ABCMainModule, MainModuleTopic, main_module_registry

# Import the Events topic from CheckMK
from cmk.gui.wato._main_module_topics import MainModuleTopicEvents


class MainModuleTicketSystem(ABCMainModule):
    """Main module for Ticket System - appears in Setup menu"""

    @property
    def mode_or_url(self) -> str:
        # This corresponds to the mode name in ModeTicketSystem
        return "ticket_system"

    @property
    def topic(self) -> MainModuleTopic:
        # Place under "Events" section in Setup menu
        return MainModuleTopicEvents

    @property
    def title(self) -> str:
        return _("Ticket System")

    @property
    def icon(self) -> StaticIcon:
        return StaticIcon(IconNames.notifications)

    @property
    def permission(self) -> None | str:
        # None means no special permission required
        # You can set a permission like "wato.tickets" if you want to restrict access
        return None

    @property
    def description(self) -> str:
        return _("Manage tickets created from monitoring alerts. View, close, and track issues.")

    @property
    def sort_index(self) -> int:
        # Position within the Events topic (lower = higher in list)
        # Notifications is typically around 10, so we put this after
        return 25

    @property
    def is_show_more(self) -> bool:
        # False = always visible, True = only in "show more" mode
        return False


# Register the main module
main_module_registry.register(MainModuleTicketSystem)
