#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CheckMK Ticket System - WATO Integration (CheckMK 2.4.0 compatible)"""

import sys
import os
from pathlib import Path

# Add plugin path - OMD_ROOT is always set by CheckMK
OMD_ROOT = os.environ['OMD_ROOT']
sys.path.insert(0, os.path.join(OMD_ROOT, 'local/lib/python3'))

# CORRECT imports for CheckMK 2.4.0
from cmk.gui.i18n import _
from cmk.gui.watolib.mode import mode_registry, WatoMode  # ← CORRECTO para 2.4.0
from cmk.gui.breadcrumb import Breadcrumb
from cmk.gui.page_menu import (
    PageMenu,
    PageMenuDropdown,
    PageMenuTopic,
    PageMenuEntry,
    make_simple_link,
)
from cmk.gui.table import table_element
from cmk.gui import http
from cmk.gui.htmllib.html import html, HTML
from cmk.gui.utils.urls import makeuri_contextless, makeactionuri
from cmk.gui.exceptions import MKUserError, HTTPRedirect
from cmk.gui.utils.transaction_manager import transactions

# Import ticket system
AVAILABLE = False
ERROR_MSG = ""

try:
    from cmk_addons.plugins.ticket_system.backend.ticket_manager import TicketManager
    from cmk_addons.plugins.ticket_system.backend.models import (
        TicketStatus,
        TicketPriority,
        TicketCategory,
    )
    AVAILABLE = True
except Exception as e:
    ERROR_MSG = str(e)


@mode_registry.register
class ModeTicketSystem(WatoMode):
    """Ticket System Dashboard"""

    @classmethod
    def name(cls):
        return "ticket_system"

    @staticmethod
    def static_permissions():
        return []

    @classmethod
    def parent_mode(cls):
        return None

    def title(self):
        return _("Ticket System")

    def page_menu(self, config, breadcrumb: Breadcrumb) -> PageMenu:
        return PageMenu(
            dropdowns=[
                PageMenuDropdown(
                    name="tickets",
                    title=_("Tickets"),
                    topics=[
                        PageMenuTopic(
                            title=_("Actions"),
                            entries=[
                                PageMenuEntry(
                                    title=_("Refresh"),
                                    icon_name="reload",
                                    item=make_simple_link(
                                        makeuri_contextless(
                                            http.request, [("mode", "ticket_system")]
                                        )
                                    ),
                                    is_shortcut=True,
                                    is_suggested=True,
                                ),
                                PageMenuEntry(
                                    title=_("Statistics"),
                                    icon_name="dashboard",
                                    item=make_simple_link(
                                        makeuri_contextless(
                                            http.request, [("mode", "ticket_stats")]
                                        )
                                    ),
                                ),
                            ],
                        ),
                    ],
                ),
            ],
            breadcrumb=breadcrumb,
        )

    def action(self, config):
        """Handle actions (delete, close, etc.)"""
        if not transactions.check_transaction():
            return None

        if not AVAILABLE:
            return None

        action = http.request.var("_action")
        ticket_id = http.request.get_integer_input("_ticket_id")

        if not action or not ticket_id:
            return None

        try:
            manager = TicketManager()
            ticket = manager.get_ticket(ticket_id)

            if not ticket:
                raise MKUserError("_ticket_id", _("Ticket #%d not found") % ticket_id)

            if action == "delete":
                manager.db.delete_ticket(ticket_id)
                html.show_message(_("Ticket #%d deleted successfully") % ticket_id)

            elif action == "close":
                manager.close_ticket_manually(
                    ticket_id,
                    user="web-admin",
                    comment="Closed from web interface"
                )
                html.show_message(_("Ticket #%d closed successfully") % ticket_id)

            elif action == "reopen":
                manager.reopen_ticket(ticket_id, reason="Reopened from web interface")
                html.show_message(_("Ticket #%d reopened successfully") % ticket_id)

        except Exception as e:
            raise MKUserError(None, _("Action failed: %s") % str(e))

        return None

    def page(self, config):
        """Render the main ticket page"""

        if not AVAILABLE:
            html.show_error(
                _(
                    "Ticket System backend not available.<br>"
                    "Error: %s<br><br>"
                    "Backend test passed, check imports."
                )
                % ERROR_MSG
            )
            return

        try:
            # Initialize manager
            manager = TicketManager()

            # Get statistics
            stats = manager.get_statistics()

            # Get current filters for AJAX refresh
            status_filter = http.request.var("status", "open")
            priority_filter = http.request.var("priority", "all")
            host_filter = http.request.var("host", "")

            # Add auto-refresh JavaScript
            refresh_interval = 30  # seconds
            ajax_url = "ajax_ticket_table.py?status=%s&priority=%s&host=%s" % (
                status_filter, priority_filter, host_filter
            )

            html.javascript("""
var ticketRefreshInterval = null;
var ticketRefreshSeconds = %d;
var ticketRefreshCountdown = ticketRefreshSeconds;
var ticketRefreshPaused = false;

function updateTicketTable() {
    if (ticketRefreshPaused) return;

    var container = document.getElementById('ticket_table_container');
    if (!container) return;

    fetch('%s')
        .then(response => response.text())
        .then(html => {
            container.innerHTML = html;
            ticketRefreshCountdown = ticketRefreshSeconds;
            updateCountdown();
        })
        .catch(err => {
            console.error('Ticket refresh error:', err);
        });
}

function updateCountdown() {
    var counter = document.getElementById('refresh_countdown');
    if (counter && !ticketRefreshPaused) {
        counter.textContent = ticketRefreshCountdown;
    }
}

function toggleRefresh() {
    ticketRefreshPaused = !ticketRefreshPaused;
    var btn = document.getElementById('toggle_refresh_btn');
    var status = document.getElementById('refresh_status');
    if (ticketRefreshPaused) {
        btn.textContent = '▶ Resume';
        btn.style.backgroundColor = '#4caf50';
        if (status) status.textContent = 'Paused';
    } else {
        btn.textContent = '⏸ Pause';
        btn.style.backgroundColor = '#ff9800';
        if (status) status.textContent = 'Active';
        ticketRefreshCountdown = ticketRefreshSeconds;
    }
}

function refreshNow() {
    ticketRefreshCountdown = 0;
    updateTicketTable();
}

// Start countdown and refresh
if (!ticketRefreshInterval) {
    ticketRefreshInterval = setInterval(function() {
        if (!ticketRefreshPaused) {
            ticketRefreshCountdown--;
            updateCountdown();
            if (ticketRefreshCountdown <= 0) {
                updateTicketTable();
            }
        }
    }, 1000);
}
""" % (refresh_interval, ajax_url))

            # Header with refresh controls
            html.h2(_("Ticket System Dashboard"))

            # Refresh control bar
            refresh_bar_html = '''
            <div style="padding: 10px; border-radius: 5px; margin-bottom: 15px; display: flex; align-items: center; gap: 15px;">
                <span style="font-weight: bold;">Auto-refresh:</span>
                <span id="refresh_status" style="color: #4caf50; font-weight: bold;">Active</span>
                <span>| Next update in <span id="refresh_countdown" style="font-weight: bold; color: #2196f3;">%d</span>s</span>
                <button id="toggle_refresh_btn" onclick="toggleRefresh()" style="background: #ff9800; color: white; border: none; padding: 5px 10px; border-radius: 3px; cursor: pointer;">⏸ Pause</button>
                <button onclick="refreshNow()" style="background: #2196f3; color: white; border: none; padding: 5px 10px; border-radius: 3px; cursor: pointer;">🔄 Refresh Now</button>
            </div>
            ''' % refresh_interval
            html.write_html(HTML(refresh_bar_html, escape=False))

            # Statistics (static, updated on full refresh)
            html.h3(_("Statistics"))
            html.open_table(class_=["data"])

            stats_rows = [
                (_("Total Tickets"), stats.get("total", 0)),
                (_("Open Tickets"), stats.get("open", 0)),
                (_("Closed Today"), stats.get("closed_today", 0)),
            ]

            for label, value in stats_rows:
                html.open_tr()
                html.th(label)
                html.td(str(value))
                html.close_tr()

            html.close_table()
            html.br()

            # Filters section
            html.h3(_("Filters"))
            html.begin_form("filters", method="GET")
            html.hidden_field("mode", "ticket_system")

            html.open_table()
            html.open_tr()

            # Status filter
            html.open_td()
            html.write_text(_("Status: "))
            html.dropdown(
                "status",
                [("all", _("All"))] + [(s.value, s.value.upper()) for s in TicketStatus],
                deflt=status_filter,  # Ya tiene "open" como default
            )
            html.close_td()

            # Priority filter
            html.open_td()
            html.write_text(_("Priority: "))
            html.dropdown(
                "priority",
                [("all", _("All"))]
                + [(p.value, p.value.upper()) for p in TicketPriority],
                deflt=priority_filter or "all",
            )
            html.close_td()

            # Host filter
            html.open_td()
            html.write_text(_("Host: "))
            html.text_input("host", default_value=host_filter or "", size=20)
            html.close_td()

            html.open_td()
            html.button("apply", _("Apply Filters"))
            html.close_td()

            html.close_tr()
            html.close_table()
            html.end_form()
            html.br()

            # Build filter kwargs
            filter_kwargs = {"limit": 100}
            if status_filter and status_filter != "all":
                filter_kwargs["status"] = TicketStatus(status_filter)
            if priority_filter and priority_filter != "all":
                filter_kwargs["priority"] = TicketPriority(priority_filter)
            if host_filter:
                filter_kwargs["host_name"] = host_filter

            # Ticket table container - this div is updated by AJAX
            html.open_div(id_="ticket_table_container")

            # Get tickets
            tickets = manager.find_tickets(**filter_kwargs)

            # Show tickets count
            html.h3(_("Tickets (%d)") % len(tickets))

            if not tickets:
                
                html.show_message(
                    _(
                        "No tickets found matching the filters.<br><br>"
                        "Tickets are created automatically when problems occur."
                        
                    )
                )
                html.close_div()  # Close ticket_table_container
                return

            # Tickets table
            with table_element(
                title=_("Tickets"), searchable=False, sortable=False
            ) as table:
                for ticket in tickets:
                    table.row()

                    # ID
                    table.cell(_("ID"), "#%d" % ticket.ticket_id)

                    # Status with color - USANDO ESTILOS INLINE
                    status_colors = {
                        TicketStatus.OPEN: "#ff4444",           # Rojo - Abierto
                        TicketStatus.IN_PROGRESS: "#ffa500",    # Naranja - En progreso
                        TicketStatus.RESOLVED: "#4caf50",       # Verde - Resuelto
                        TicketStatus.CLOSED: "#999999",         # Gris - Cerrado
                        TicketStatus.ON_HOLD: "#ff9800",        # Amarillo oscuro - En espera
                    }
                    status_color = status_colors.get(ticket.status, "#999999")
                    status_html = '<span style="background-color: %s; color: white; padding: 3px 8px; border-radius: 3px; font-weight: bold; display: inline-block;">%s</span>' % (
                        status_color,
                        ticket.status.value.upper()
                    )
                    table.cell(_("Status"), HTML(status_html, escape=False))

                    # Priority with color - USANDO ESTILOS INLINE
                    priority_colors = {
                        TicketPriority.URGENT: "#d32f2f",       # Rojo intenso
                        TicketPriority.CRITICAL: "#f44336",     # Rojo
                        TicketPriority.HIGH: "#ff9800",         # Amarillo/Naranja
                        TicketPriority.MEDIUM: "#2196f3",       # Azul
                        TicketPriority.LOW: "#9e9e9e",          # Gris
                    }
                    priority_color = priority_colors.get(ticket.priority, "#9e9e9e")
                    priority_html = '<span style="background-color: %s; color: white; padding: 3px 8px; border-radius: 3px; font-weight: bold; display: inline-block;">%s</span>' % (
                        priority_color,
                        ticket.priority.value.upper()
                    )
                    table.cell(_("Priority"), HTML(priority_html, escape=False))

                    # Category
                    table.cell(
                        _("Category"),
                        ticket.category.value.replace("_", " ").title(),
                    )

                    # Host - con enlace a la vista del host
                    host_url = "../check_mk/view.py?view_name=host&host=%s" % ticket.host_name
                    host_link = '<a href="%s" target="_blank">%s</a>' % (host_url, ticket.host_name)
                    table.cell(_("Host"), HTML(host_link, escape=False))

                    # Service - con enlace a la vista del servicio
                    if ticket.service_description:
                        import urllib.parse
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
                    table.cell(
                        _("Created"), ticket.created_at.strftime("%Y-%m-%d %H:%M")
                    )

                    # Actions - MÚLTIPLES BOTONES
                    actions_html = []

                    # Ver detalles
                    details_url = makeuri_contextless(
                        http.request,
                        [("mode", "ticket_details"), ("ticket_id", str(ticket.ticket_id))],
                    )
                    actions_html.append(
                        '<a href="%s" title="%s">👁️</a>' % (details_url, _("View details"))
                    )

                    # Cerrar (si está abierto)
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
                        actions_html.append(
                            '<a href="%s" title="%s">✅</a>' % (close_url, _("Close ticket"))
                        )

                    # Reabrir (si está cerrado)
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
                        actions_html.append(
                            '<a href="%s" title="%s">🔄</a>' % (reopen_url, _("Reopen ticket"))
                        )

                    # Comentar
                    comment_url = makeuri_contextless(
                        http.request,
                        [("mode", "ticket_comment"), ("ticket_id", str(ticket.ticket_id))],
                    )
                    actions_html.append(
                        '<a href="%s" title="%s">💬</a>' % (comment_url, _("Add comment"))
                    )

                    # Eliminar
                    delete_url = makeactionuri(
                        http.request,
                        transactions,
                        [
                            ("mode", "ticket_system"),
                            ("_action", "delete"),
                            ("_ticket_id", str(ticket.ticket_id)),
                        ],
                    )
                    actions_html.append(
                        '<a href="%s" title="%s" onclick="return confirm(\'%s\')">🗑️</a>' % (
                            delete_url,
                            _("Delete ticket"),
                            _("Are you sure you want to delete this ticket?")
                        )
                    )

                    table.cell(_("Actions"), HTML(' &nbsp; '.join(actions_html), escape=False))

            # Close ticket table container
            html.close_div()

        except Exception as e:
            import traceback

            html.show_error(_("Error loading tickets: %s") % str(e))
            html.pre(traceback.format_exc())


@mode_registry.register
class ModeTicketDetails(WatoMode):
    """Ticket Details Page"""

    @classmethod
    def name(cls):
        return "ticket_details"

    @staticmethod
    def static_permissions():
        return []

    @classmethod
    def parent_mode(cls):
        return ModeTicketSystem

    def title(self):
        ticket_id = http.request.get_integer_input("ticket_id")
        return _("Ticket #%d") % ticket_id if ticket_id else _("Ticket Details")

    def page_menu(self, config, breadcrumb: Breadcrumb) -> PageMenu:
        return PageMenu(
            dropdowns=[
                PageMenuDropdown(
                    name="actions",
                    title=_("Actions"),
                    topics=[
                        PageMenuTopic(
                            title=_("Navigation"),
                            entries=[
                                PageMenuEntry(
                                    title=_("Back to Dashboard"),
                                    icon_name="back",
                                    item=make_simple_link(
                                        makeuri_contextless(
                                            http.request, [("mode", "ticket_system")]
                                        )
                                    ),
                                    is_shortcut=True,
                                ),
                            ],
                        ),
                    ],
                ),
            ],
            breadcrumb=breadcrumb,
        )

    def page(self, config):
        """Show ticket details"""
        if not AVAILABLE:
            html.show_error(_("Ticket System not available"))
            return

        ticket_id = http.request.get_integer_input("ticket_id")
        if not ticket_id:
            html.show_error(_("No ticket ID provided"))
            return

        try:
            manager = TicketManager()
            ticket = manager.get_ticket(ticket_id)

            if not ticket:
                html.show_error(_("Ticket #%d not found") % ticket_id)
                return

            # Show details
            html.h2(_("Ticket #%d Details") % ticket_id)
            html.br()

            html.open_table(class_=["data"])

            # Basic details
            basic_details = [
                (_("Title"), ticket.title),
                (_("Status"), ticket.status.value.upper()),
                (_("Priority"), ticket.priority.value.upper()),
                (_("Category"), ticket.category.value.replace("_", " ").title()),
            ]

            for label, value in basic_details:
                html.open_tr()
                html.th(label)
                html.td(str(value))
                html.close_tr()

            # Host - con enlace
            import urllib.parse
            host_url = "../check_mk/view.py?view_name=host&host=%s" % ticket.host_name
            host_link = '<a href="%s" target="_blank">%s</a>' % (host_url, ticket.host_name)
            html.open_tr()
            html.th(_("Host"))
            html.td(HTML(host_link, escape=False))
            html.close_tr()

            # Service - con enlace
            html.open_tr()
            html.th(_("Service"))
            if ticket.service_description:
                service_url = "../check_mk/view.py?view_name=service&host=%s&service=%s" % (
                    ticket.host_name,
                    urllib.parse.quote(ticket.service_description)
                )
                service_link = '<a href="%s" target="_blank">%s</a>' % (service_url, ticket.service_description)
                html.td(HTML(service_link, escape=False))
            else:
                html.td("-")
            html.close_tr()

            # Rest of details
            other_details = [
                (_("Current State"), ticket.current_state),
                (_("Output"), ticket.output),
                (_("Created"), ticket.created_at.strftime("%Y-%m-%d %H:%M:%S")),
                (_("Updated"), ticket.updated_at.strftime("%Y-%m-%d %H:%M:%S")),
            ]

            if ticket.long_output:
                other_details.append((_("Long Output"), ticket.long_output))

            if ticket.resolved_at:
                other_details.append(
                    (_("Resolved"), ticket.resolved_at.strftime("%Y-%m-%d %H:%M:%S"))
                )

            if ticket.closed_at:
                other_details.append(
                    (_("Closed"), ticket.closed_at.strftime("%Y-%m-%d %H:%M:%S"))
                )

            for label, value in other_details:
                html.open_tr()
                html.th(label)
                html.td(str(value))
                html.close_tr()

            html.close_table()

            # History
            if ticket.history:
                html.br()
                html.h3(_("History"))

                with table_element(title=_("History"), searchable=False) as table:
                    for entry in ticket.history:
                        table.row()
                        table.cell(
                            _("Timestamp"), entry.timestamp.strftime("%Y-%m-%d %H:%M:%S")
                        )
                        table.cell(_("User"), entry.user)
                        table.cell(
                            _("Action"), entry.action.replace("_", " ").title()
                        )
                        table.cell(_("Comment"), entry.comment or "-")

        except Exception as e:
            import traceback

            html.show_error(_("Error: %s") % str(e))
            html.pre(traceback.format_exc())


@mode_registry.register
class ModeTicketComment(WatoMode):
    """Add Comment to Ticket"""

    @classmethod
    def name(cls):
        return "ticket_comment"

    @staticmethod
    def static_permissions():
        return []

    @classmethod
    def parent_mode(cls):
        return ModeTicketSystem

    def title(self):
        ticket_id = http.request.get_integer_input("ticket_id")
        return _("Add Comment - Ticket #%d") % ticket_id if ticket_id else _("Add Comment")

    def page_menu(self, config, breadcrumb: Breadcrumb) -> PageMenu:
        return PageMenu(
            dropdowns=[
                PageMenuDropdown(
                    name="actions",
                    title=_("Actions"),
                    topics=[
                        PageMenuTopic(
                            title=_("Navigation"),
                            entries=[
                                PageMenuEntry(
                                    title=_("Back"),
                                    icon_name="back",
                                    item=make_simple_link(
                                        makeuri_contextless(
                                            http.request, [("mode", "ticket_system")]
                                        )
                                    ),
                                    is_shortcut=True,
                                ),
                            ],
                        ),
                    ],
                ),
            ],
            breadcrumb=breadcrumb,
        )

    def action(self, config):
        """Handle comment submission"""
        if not transactions.check_transaction():
            return None

        ticket_id = http.request.get_integer_input("ticket_id")
        comment = http.request.var("comment")

        if not ticket_id or not comment:
            return None

        try:
            manager = TicketManager()
            manager.add_comment(
                ticket_id,
                comment,
                user="web-admin"
            )
        except Exception as e:
            raise MKUserError(None, _("Error adding comment: %s") % str(e))

        # Redirect se hace FUERA del try-except para que no sea capturado
        html.show_message(_("Comment added successfully"))
        raise HTTPRedirect(
            makeuri_contextless(
                http.request,
                [("mode", "ticket_details"), ("ticket_id", str(ticket_id))]
            )
        )

    def page(self, config):
        """Show comment form"""
        if not AVAILABLE:
            html.show_error(_("Ticket System not available"))
            return

        ticket_id = http.request.get_integer_input("ticket_id")
        if not ticket_id:
            html.show_error(_("No ticket ID provided"))
            return

        try:
            manager = TicketManager()
            ticket = manager.get_ticket(ticket_id)

            if not ticket:
                html.show_error(_("Ticket #%d not found") % ticket_id)
                return

            html.h2(_("Add Comment - Ticket #%d") % ticket_id)
            html.p(_("Ticket: %s") % ticket.title)
            html.br()

            html.begin_form("comment", method="POST")
            html.hidden_field("mode", "ticket_comment")
            html.hidden_field("ticket_id", str(ticket_id))

            html.open_table()
            html.open_tr()
            html.th(_("Comment"))
            html.open_td()
            html.text_area("comment", "", rows=5, cols=60)
            html.close_td()
            html.close_tr()
            html.close_table()

            html.button("save", _("Add Comment"))
            html.end_form()

        except Exception as e:
            html.show_error(_("Error: %s") % str(e))


@mode_registry.register
class ModeTicketStats(WatoMode):
    """Ticket Statistics Page"""

    @classmethod
    def name(cls):
        return "ticket_stats"

    @staticmethod
    def static_permissions():
        return []

    @classmethod
    def parent_mode(cls):
        return ModeTicketSystem

    def title(self):
        return _("Ticket Statistics")

    def page_menu(self, config, breadcrumb: Breadcrumb) -> PageMenu:
        return PageMenu(
            dropdowns=[
                PageMenuDropdown(
                    name="actions",
                    title=_("Actions"),
                    topics=[
                        PageMenuTopic(
                            title=_("Navigation"),
                            entries=[
                                PageMenuEntry(
                                    title=_("Back to Dashboard"),
                                    icon_name="back",
                                    item=make_simple_link(
                                        makeuri_contextless(
                                            http.request, [("mode", "ticket_system")]
                                        )
                                    ),
                                    is_shortcut=True,
                                ),
                            ],
                        ),
                    ],
                ),
            ],
            breadcrumb=breadcrumb,
        )

    def page(self, config):
        """Show statistics"""
        if not AVAILABLE:
            html.show_error(_("Ticket System not available"))
            return

        try:
            manager = TicketManager()
            stats = manager.get_statistics()

            html.h2(_("Ticket Statistics"))
            html.br()

            # Overall stats
            html.h3(_("Overall"))
            html.open_table(class_=["data"])
            html.open_tr()
            html.th(_("Total Tickets"))
            html.td(str(stats.get("total", 0)))
            html.close_tr()
            html.close_table()
            html.br()

            # By status
            html.h3(_("By Status"))
            html.open_table(class_=["data"])
            for status, count in stats.get("by_status", {}).items():
                html.open_tr()
                html.th(status.upper())
                html.td(str(count))
                html.close_tr()
            html.close_table()
            html.br()

            # By priority
            html.h3(_("By Priority"))
            html.open_table(class_=["data"])
            for priority, count in stats.get("by_priority", {}).items():
                html.open_tr()
                html.th(priority.upper())
                html.td(str(count))
                html.close_tr()
            html.close_table()
            html.br()

            # By category
            html.h3(_("By Category"))
            html.open_table(class_=["data"])
            for category, count in stats.get("by_category", {}).items():
                html.open_tr()
                html.th(category.replace("_", " ").title())
                html.td(str(count))
                html.close_tr()
            html.close_table()

        except Exception as e:
            import traceback

            html.show_error(_("Error: %s") % str(e))
            html.pre(traceback.format_exc())

