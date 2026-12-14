#!/usr/bin/env python3
# GUI-Seite: Netzwerk-Topologie einer Hostgruppe als draw.io-Datei herunterladen.
import os
import re
from html import escape

from cmk.gui import sites
from cmk.gui.breadcrumb import make_simple_page_breadcrumb
from cmk.gui.htmllib.header import make_header
from cmk.gui.htmllib.html import html
from cmk.gui.http import response
from cmk.gui.log import logger
from cmk.gui.logged_in import user
from cmk.gui.main_menu import main_menu_registry
from cmk.gui.page_menu import PageMenu
from cmk.gui.pages import Page, PageContext, PageEndpoint, page_registry
from cmk.gui.utils.html import HTML

from cmk_addons.plugins.topology_drawio import export as topo_export

_TITLE = "NVDCT Topologie als draw.io exportieren"


def _query(query):
    # sites.live() beachtet die Sichtbarkeit des angemeldeten Benutzers
    return sites.live().query(query)


class TopologyDrawioPage(Page):
    def page(self, ctx: PageContext) -> None:
        user.need_permission("general.parent_child_topology")
        request = ctx.request
        group = request.var("hostgroup", "")
        all_endpoints = request.var("all_endpoints") == "1"
        one_page = request.var("one_page") == "1"
        start = request.var("host", "").strip()
        depth_text = request.var("depth", "2")
        depth = min(max(int(depth_text), 1), 6) if depth_text.isdigit() else 2
        topology = os.path.join(
            os.environ["OMD_ROOT"], "var/check_mk/topology/data/default/data_L2_LLDP.json"
        )
        error = ""
        if request.var("download") and (group or start):
            if not re.fullmatch(r"[\w.-]+", start or group):
                error = "Ungültiger Name."
            elif not os.path.exists(topology):
                error = "Es gibt noch keine LLDP-Topologie (NVDCT-Lauf fehlt)."
            else:
                try:
                    self._download(ctx, group, topology, all_endpoints, one_page, start, depth)
                    return
                except ValueError as exc:
                    error = str(exc)
        self._form(group, all_endpoints, one_page, start, depth, error)

    def _download(
        self,
        ctx: PageContext,
        group: str,
        topology: str,
        all_endpoints: bool,
        one_page: bool,
        start: str,
        depth: int,
    ) -> None:
        # Links in der Datei sollen auf die Adresse zeigen, die der Benutzer nutzt
        # (auch hinter einem Proxy): zuerst aus dem Referer, sonst aus dem Host-Header.
        path = f"/{os.environ['OMD_SITE']}/check_mk/"
        referer = ctx.request.headers.get("Referer", "")
        match = re.match(r"https?://[^/?#]+" + re.escape(path), referer)
        if match:
            gui_url = match.group(0)
        else:
            host = ctx.request.headers.get("X-Forwarded-Host") or ctx.request.host
            gui_url = "https://" + host.split(",")[0].strip() + path
        content = topo_export.export(
            _query, group, gui_url, topology, all_endpoints, one_page, start or None, depth
        )
        name = f"{start}_{depth}Ebenen" if start else group
        response.set_content_type("text/plain")
        response.headers["Content-Disposition"] = f'attachment; filename="Topologie_{name}.drawio"'
        response.set_data(content.encode("utf-8"))

    def _form(
        self, group: str, all_endpoints: bool, one_page: bool, start: str, depth: int, error: str
    ) -> None:
        breadcrumb = make_simple_page_breadcrumb(main_menu_registry.menu_monitoring(), _TITLE)
        make_header(html, _TITLE, breadcrumb, PageMenu(breadcrumb=breadcrumb))
        if error:
            html.show_error(error)

        rows = _query("GET hostgroups\nColumns: name alias num_hosts\n")
        # nur Gruppen mit Hosts, nach Alias sortiert
        rows = sorted((r for r in rows if r[2]), key=lambda r: r[1].lower())
        options = "".join(
            '<option value="%s"%s>%s (%d Hosts)</option>'
            % (escape(name), " selected" if name == group else "", escape(alias), count)
            for name, alias, count in rows
        )
        checked = " checked" if all_endpoints else ""
        suggestions = "".join(
            '<option value="%s">' % escape(r[0])
            for r in _query("GET hosts\nColumns: name\nFilter: name ~~ ^(sw|r|rt|fw|wlc)[-_]\n")
        )
        checked_one = " checked" if one_page else ""
        html.write_html(HTML.without_escaping(f"""
<div style="padding:10px 0;max-width:720px">
  <p>Erzeugt aus den LLDP-Daten eine Zeichnung des Standorts: Switches mit Status,
     direkte Nachbarn, Portnamen an den Verbindungen. Die Datei lässt sich in draw.io
     (app.diagrams.net oder Desktop-App) öffnen und weiterbearbeiten.</p>
  <p>Große Standorte werden auf mehrere Seiten verteilt: eine Übersicht, je Bereich
     (aus den Switchnamen) eine Seite und eine Liste der Hosts ohne LLDP-Verbindung.</p>
  <h3>Rund um einen Host</h3>
  <form method="get" action="topology_drawio.py">
    <p><label>Hostname<br>
      <input type="text" name="host" list="topo_hosts" value="{escape(start)}" required
             style="min-width:420px;padding:3px" placeholder="z. B. sw-de-ber-core-01" autocomplete="off"></label>
      <datalist id="topo_hosts">{suggestions}</datalist></p>
    <p><label>Ebenen (1 bis 6)<br>
      <input type="number" name="depth" value="{depth}" min="1" max="6" style="width:80px;padding:3px"></label></p>
    <p><label><input type="checkbox" name="all_endpoints" value="1"{checked}>
      Geräte ohne Namen (nur MAC) einzeln zeichnen</label></p>
    <p><button type="submit" name="download" value="1" class="button hot">draw.io herunterladen</button></p>
  </form>
  <h3>Ganzer Standort</h3>
  <form method="get" action="topology_drawio.py">
    <p><label>Standort / Hostgruppe<br>
      <select name="hostgroup" style="min-width:420px;padding:3px">{options}</select></label></p>
    <p><label><input type="checkbox" name="all_endpoints" value="1"{checked}>
      Geräte ohne Namen (nur MAC) einzeln zeichnen</label></p>
    <p><label><input type="checkbox" name="one_page" value="1"{checked_one}>
      Alles auf eine Seite zeichnen</label></p>
    <p><button type="submit" name="download" value="1" class="button hot">draw.io herunterladen</button></p>
  </form>
  <p><a href="network_topology.py">Zur Netzwerk-Topologie in Checkmk</a></p>
</div>"""))
        html.footer()


page_registry.register(PageEndpoint("topology_drawio", TopologyDrawioPage()))


def _add_to_monitor_menu() -> None:
    """Eintrag unter Monitor > Overview. Checkmk bietet dafür keine Registry,
    deshalb wird die Funktion ergänzt, die die Menüeinträge sammelt."""
    from cmk.gui.sidebar._snapin import _views
    from cmk.gui.type_defs import DynamicIconName

    original = _views.view_menu_items
    if getattr(original, "_has_topology_drawio", False):
        return

    def view_menu_items(user_permissions):
        items = original(user_permissions)
        if user.may("general.parent_child_topology"):
            spec = {
                "title": "Topologie-Export (draw.io)",
                "topic": "overview",
                "sort_index": 51,
                "is_show_more": False,
                "hidden": False,
                "icon": DynamicIconName("network_topology"),
                "context": {},
                "single_infos": [],
                "add_context_to_title": False,
                "main_menu_search_terms": ["nvdct", "drawio", "topologie", "topology"],
            }
            items.append(_views.VisualMenuItem("pages", _views.VisualItem("topology_drawio", spec)))
        return items

    view_menu_items._has_topology_drawio = True
    _views.view_menu_items = view_menu_items
    # Die Pro-Edition baut das Menü in einem eigenen Modul (zusammen mit den Reports)
    # und hat die Funktion dort unter eigenem Namen importiert.
    try:
        from cmk.gui.nonfree.pro.reporting import _snapin as reporting_menu
    except ImportError:
        return
    reporting_menu.view_menu_items = view_menu_items


try:
    _add_to_monitor_menu()
except Exception:  # nach einem Checkmk-Update darf das die GUI nicht stören
    logger.exception("topology_drawio: Monitor-Menüeintrag nicht möglich")
