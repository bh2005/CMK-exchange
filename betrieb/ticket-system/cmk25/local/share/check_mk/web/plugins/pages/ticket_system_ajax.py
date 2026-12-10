#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CheckMK Ticket System - AJAX endpoint for auto-refresh
Returns only the ticket table HTML without full page layout
"""

import sys
import os
import urllib.parse

OMD_ROOT = os.environ.get('OMD_ROOT', '')
if OMD_ROOT:
    sys.path.insert(0, os.path.join(OMD_ROOT, 'local/lib/python3'))

from cmk.gui.pages import Page, PageContext, PageEndpoint, PageResult, page_registry
from cmk.gui.i18n import _
from cmk.gui import http
from cmk.gui.htmllib.html import html, HTML
from cmk.gui.table import table_element
from cmk.gui.utils.urls import makeuri_contextless, makeactionuri
from cmk.gui.utils.transaction_manager import transactions

# Import ticket system
AVAILABLE = False
try:
    from cmk_addons.plugins.ticket_system.backend.ticket_manager import TicketManager
    from cmk_addons.plugins.ticket_system.backend.models import (
        TicketStatus,
        TicketPriority,
    )
    AVAILABLE = True
except Exception:
    pass


class PageAjaxTicketTable(Page):
    """AJAX endpoint that returns ticket table HTML"""

    def page(self, ctx: PageContext) -> PageResult:
        """Return ticket table as HTML fragment"""
        if not AVAILABLE:
            html.open_div(class_="error")
            html.write_text("Ticket System not available")
            html.close_div()
            return

        try:
            # Get filters from request
            status_filter = ctx.request.var("status", "open")
            priority_filter = ctx.request.var("priority")
            host_filter = ctx.request.var("host")

            # Build filter kwargs
            manager = TicketManager()
            filter_kwargs = {"limit": 100}

            if status_filter and status_filter != "all":
                filter_kwargs["status"] = TicketStatus(status_filter)
            if priority_filter and priority_filter != "all":
                filter_kwargs["priority"] = TicketPriority(priority_filter)
            if host_filter:
                filter_kwargs["host_name"] = host_filter

            # Get tickets
            tickets = manager.find_tickets(**filter_kwargs)

            # Get statistics
            stats = manager.get_statistics()

            # Output stats using proper HTML methods
            html.open_div(id_="ticket_stats")
            html.b(_("Total") + ": ")
            html.write_text(str(stats.get("total", 0)))
            html.write_text(" | ")
            html.b(_("Open") + ": ")
            html.write_text(str(stats.get("open", 0)))
            html.write_text(" | ")
            html.b(_("Closed Today") + ": ")
            html.write_text(str(stats.get("closed_today", 0)))
            html.close_div()
            html.br()

            # Ticket count header
            html.h3(_("Tickets (%d)") % len(tickets))

            if not tickets:
                html.open_div(class_="message")
                html.write_text(_("No tickets found matching the filters."))
                html.close_div()
                return

            # Build table using CheckMK's table_element
            status_colors = {
                TicketStatus.OPEN: "#ff4444",
                TicketStatus.IN_PROGRESS: "#ffa500",
                TicketStatus.RESOLVED: "#4caf50",
                TicketStatus.CLOSED: "#999999",
                TicketStatus.ON_HOLD: "#ff9800",
            }

            priority_colors = {
                TicketPriority.URGENT: "#d32f2f",
                TicketPriority.CRITICAL: "#f44336",
                TicketPriority.HIGH: "#ff9800",
                TicketPriority.MEDIUM: "#2196f3",
                TicketPriority.LOW: "#9e9e9e",
            }

            with table_element(title=_("Tickets"), searchable=False, sortable=False) as table:
                for ticket in tickets:
                    table.row()

                    # ID
                    table.cell(_("ID"), "#%d" % ticket.ticket_id)

                    # Status with color
                    status_color = status_colors.get(ticket.status, "#999999")
                    status_html = '<span style="background-color: %s; color: white; padding: 3px 8px; border-radius: 3px; font-weight: bold;">%s</span>' % (
                        status_color, ticket.status.value.upper()
                    )
                    table.cell(_("Status"), HTML(status_html, escape=False))

                    # Priority with color
                    priority_color = priority_colors.get(ticket.priority, "#9e9e9e")
                    priority_html = '<span style="background-color: %s; color: white; padding: 3px 8px; border-radius: 3px; font-weight: bold;">%s</span>' % (
                        priority_color, ticket.priority.value.upper()
                    )
                    table.cell(_("Priority"), HTML(priority_html, escape=False))

                    # Category
                    table.cell(_("Category"), ticket.category.value.replace("_", " ").title())

                    # Host
                    host_url = "../check_mk/view.py?view_name=host&host=%s" % ticket.host_name
                    host_link = '<a href="%s" target="_blank">%s</a>' % (host_url, ticket.host_name)
                    table.cell(_("Host"), HTML(host_link, escape=False))

                    # Service
                    if ticket.service_description:
                        service_url = "../check_mk/view.py?view_name=service&host=%s&service=%s" % (
                            ticket.host_name,
                            urllib.parse.quote(ticket.service_description)
                        )
                        service_link = '<a href="%s" target="_blank">%s</a>' % (service_url, ticket.service_description)
                        table.cell(_("Service"), HTML(service_link, escape=False))
                    else:
                        table.cell(_("Service"), "-")

                    # Title
                    table.cell(_("Title"), ticket.title)

                    # State
                    table.cell(_("State"), ticket.current_state)

                    # Created
                    table.cell(_("Created"), ticket.created_at.strftime("%Y-%m-%d %H:%M"))

                    # Actions
                    actions_html = []

                    # View details
                    details_url = makeuri_contextless(
                        http.request,
                        [("mode", "ticket_details"), ("ticket_id", str(ticket.ticket_id))],
                    )
                    actions_html.append('<a href="%s" title="%s">👁️</a>' % (details_url, _("View details")))

                    # Close (if open)
                    if ticket.status == TicketStatus.OPEN:
                        close_url = makeactionuri(
                            http.request,
                            transactions,
                            [
                                ("mode", "ticket_system"),
                                ("_action", "close"),
                                ("_ticket_id", str(ticket.ticket_id)),
                            ],
                        )
                        actions_html.append('<a href="%s" title="%s">✅</a>' % (close_url, _("Close ticket")))

                    # Reopen (if closed)
                    elif ticket.status in [TicketStatus.CLOSED, TicketStatus.RESOLVED]:
                        reopen_url = makeactionuri(
                            http.request,
                            transactions,
                            [
                                ("mode", "ticket_system"),
                                ("_action", "reopen"),
                                ("_ticket_id", str(ticket.ticket_id)),
                            ],
                        )
                        actions_html.append('<a href="%s" title="%s">🔄</a>' % (reopen_url, _("Reopen ticket")))

                    # Comment
                    comment_url = makeuri_contextless(
                        http.request,
                        [("mode", "ticket_comment"), ("ticket_id", str(ticket.ticket_id))],
                    )
                    actions_html.append('<a href="%s" title="%s">💬</a>' % (comment_url, _("Add comment")))

                    table.cell(_("Actions"), HTML(' &nbsp; '.join(actions_html), escape=False))

        except Exception as e:
            import traceback
            html.open_div(class_="error")
            html.write_text("Error: %s" % str(e))
            html.close_div()
            html.pre(traceback.format_exc())


page_registry.register(PageEndpoint("ajax_ticket_table", PageAjaxTicketTable()))
