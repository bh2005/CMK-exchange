"""Netzwerk-Topologie (NVDCT, LLDP/CDP) einer Hostgruppe als draw.io-Datei.

Wird von der GUI-Seite topology_drawio.py benutzt; `query` ist eine Funktion,
die eine Livestatus-Abfrage ausführt und eine Liste von Zeilen liefert.
"""
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime
from urllib.parse import quote
from xml.sax.saxutils import quoteattr

MAC = re.compile(r"^([0-9A-F]{2}[:-]){5}[0-9A-F]{2}$|^[0-9A-F]{4}\.[0-9A-F]{4}\.[0-9A-F]{4}$|^[0-9A-F]{12}$", re.I)
PORTNAME = re.compile(r"^vmnic\d+$", re.I)   # ESXi-NIC ohne Systemnamen
NETDEV = re.compile(r"^(sw|r|rt|fw|wlc|igw|egw)[-_]", re.I)

W, H, GAP_X, GAP_Y, PER_ROW = 180, 50, 50, 170, 10

SPLIT_FROM = 60   # ab so vielen Kästen wird nach Bereichen auf mehrere Seiten verteilt
MAX_AREA = 40     # größere Bereiche werden nach dem nächsten Namensteil unterteilt
MIN_AREA = 4      # kleinere Bereiche werden zusammengefasst
MAX_BOXES = 40    # Seiten mit mehr Kästen (mit Endgeräten) werden entlang der Verbindungen geteilt
CORE = re.compile(r"-(bb|core|l3core)(-|$)")
CORE_HOST = re.compile(r"-(bb|core|l3core)-")
COUNTRIES = {"de", "fr", "ca", "us", "gb", "nl", "be", "es", "pt", "pl", "cz", "at", "ch", "it", "pe", "cl", "br", "sg", "in"}

# Bedeutung der Kürzel im ersten Namensteil (Seitennamen): dc-a -> "Rechenzentrum a".
# Die Liste steht in ~/etc/check_mk/topology_drawio_abbrev.json (siehe topology_drawio_abbrev.json.example
# in der README) und wird bei jedem Export gelesen: Eintrag ändern, ergänzen oder löschen, kein
# Neustart nötig. Fehlt die Datei oder ist sie ungültig, gilt diese eingebaute Liste (leer).
# Schlüssel mit "_" am Anfang sind Kommentare.
ABBREV = {}
ABBREV_FILE = os.path.join(os.environ.get("OMD_ROOT", ""), "etc/check_mk/topology_drawio_abbrev.json")
_LABEL = re.compile(r"^(Umfeld )?([A-Za-z0-9_]+)(.*)$")


def _abbrev():
    try:
        with open(ABBREV_FILE, encoding="utf-8") as fh:
            data = json.load(fh)
        return {str(k).lower(): str(v) for k, v in data.items() if not str(k).startswith("_")}
    except (OSError, ValueError, AttributeError):
        return dict(ABBREV)


def pretty(label, table=None):
    """dc-a -> Rechenzentrum a, Umfeld dc-a-033 -> Umfeld Rechenzentrum a-033, wh übrige -> Lager übrige."""
    table = table if table is not None else _abbrev()
    match = _LABEL.match(label)
    if not match or match.group(2).lower() not in table:
        return label
    prefix, token, rest = match.groups()
    return f"{prefix or ''}{table[token.lower()]}{(' ' + rest[1:]) if rest[:1] == '-' else rest}"


STYLE = {
    "up": "rounded=1;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;fontStyle=1;",
    "down": "rounded=1;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;fontStyle=1;",
    "ext": "rounded=1;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;dashed=1;",
    "unknown": "rounded=1;whiteSpace=wrap;html=1;fillColor=#f5f5f5;strokeColor=#999999;dashed=1;",
    "macs": "shape=note;size=12;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;fontSize=11;",
}


def split_port(key):
    port, host = key.rsplit("@", 1)
    return port, host


def collect(query, group, topology, all_endpoints, start=None, depth=2):
    """Verbindungen einer Hostgruppe, oder (mit start) alles bis "depth" Ebenen um einen Host."""
    hosts = {r[0].lower(): {"name": r[0], "ip": r[1], "state": r[2], "groups": r[3]}
             for r in query("GET hosts\nColumns: name address state groups\n")}
    with open(topology) as fh:
        data = json.load(fh)

    pairs = []                        # (host_a, host_b, port_a, port_b)
    names = {}
    for conn in data["connections"]:
        a, b = conn[0]
        if "@" not in a or "@" not in b:
            continue                  # Zuordnung Port -> Host
        (pa, ha), (pb, hb) = split_port(a), split_port(b)
        ka, kb = ha.lower(), hb.lower()
        if ka == kb:
            continue
        names.setdefault(ka, ha)
        names.setdefault(kb, hb)
        if ka > kb:
            ka, kb, pa, pb = kb, ka, pb, pa
        pairs.append((ka, kb, pa, pb))

    if start:
        adj = defaultdict(set)
        for ka, kb, _pa, _pb in pairs:
            adj[ka].add(kb)
            adj[kb].add(ka)
        if start not in adj:
            what = "hat keine LLDP-Verbindungen" if start in hosts else "ist nicht bekannt"
            raise ValueError(f"Der Host {start} {what}.")
        local, frontier = {start}, [start]
        for _ in range(depth):
            frontier = sorted({n for k in frontier for n in adj[k]} - local)
            local.update(frontier)
    else:
        local = {k for k, v in hosts.items() if group in v["groups"]}
        if not local:
            raise ValueError(f"Keine Hosts in der Hostgruppe {group}")

    links = defaultdict(set)          # (host_a, host_b) -> {(port_a, port_b)}
    for ka, kb, pa, pb in pairs:
        both = ka in local and kb in local
        if both or (not start and (ka in local or kb in local)):
            links[(ka, kb)].add((pa, pb))

    macs = defaultdict(set)           # lokaler Switch -> unbekannte MAC-Nachbarn
    if not all_endpoints:
        for (a, b) in list(links):
            for mac, other in ((a, b), (b, a)):
                if (MAC.match(mac) or PORTNAME.match(mac)) and mac not in hosts and mac != start:
                    macs[other].add(mac)
                    del links[(a, b)]
                    break
        local -= {mac for found in macs.values() for mac in found}

    nodes = {}
    for key in local | {k for pair in links for k in pair}:
        info = hosts.get(key)
        name = info["name"] if info else names.get(key, key)
        if info and key in local:
            kind = "up" if int(info["state"]) == 0 else "down"
        else:
            kind = "ext" if info else "unknown"
        nodes[key] = {"name": name, "ip": info["ip"] if info else "", "kind": kind, "known": bool(info)}
    for switch, found in macs.items():
        key = "macs:" + switch
        nodes[key] = {"name": f"{len(found)} {'Gerät' if len(found) == 1 else 'Geräte'} ohne Namen<br>(nur MAC/Portname)", "ip": "", "kind": "macs", "known": False}
        links[(switch, key)] = set()
    if start:
        nodes[start]["start"] = True
    return nodes, links, local


MAX_NAME = 26       # längere Namensteile in Seitennamen werden gekürzt
TOP_SLOTS = 16      # Breite der Reihe mit Netzgeräten außerhalb, danach neue Reihe
MAX_SLOTS = 9       # Breite einer Zeile im Baum, danach Umbruch
LEAF_COLS = 6      # Endgeräte unter einem Switch: so viele je Zeile
STEP_Y = H + 90    # Abstand der Ebenen
LEAF_STEP_Y = H + 25


def layout(nodes, links, local, roots=None):
    """Baum-Layout: Kern/Start oben, Unterswitches darunter, Endgeräte als Block unter ihrem Switch.

    Netzgeräte außerhalb des Standorts stehen in einer Reihe ganz oben. Weitere
    Verbindungen, die nicht zum Baum gehören, werden als normale Linien gezeichnet.
    """
    adj = defaultdict(set)
    for a, b in links:
        adj[a].add(b)
        adj[b].add(a)
    top = {k for k in nodes if k not in local and NETDEV.match(nodes[k]["name"])}
    inside = set(nodes) - top
    core = [k for k in (roots or [k for k in local if CORE_HOST.search(k)]) if k in inside]
    if not core:
        # Wurzel: Switches mit Verbindungen nach außerhalb dieser Seite (Uplink), sonst die am stärksten vernetzten
        def uplinks(k):
            return len([n for n in adj[k] - local if not n.startswith("macs:")])
        core = sorted(local & inside, key=lambda k: (-uplinks(k), -len(adj[k] & inside), k))[:2]
        if not any(uplinks(k) for k in core):
            core = core[:2]

    parent, depth = {}, {}

    def grow(root):
        parent[root], depth[root] = None, 0
        frontier = [root]
        while frontier:
            nxt = []
            for k in frontier:
                for n in sorted(adj[k] & inside, key=lambda n: (-len(adj[n] & inside), nodes[n]["name"].lower())):
                    if n not in depth:
                        parent[n], depth[n] = k, depth[k] + 1
                        nxt.append(n)
            frontier = nxt

    for k in sorted(core):
        if k not in depth:
            grow(k)
    for k in sorted(inside - set(depth), key=lambda k: (k not in local, -len(adj[k] & inside), k)):
        if k not in depth:
            grow(k)

    children = defaultdict(list)
    for k, p in parent.items():
        if p is not None:
            children[p].append(k)
    for kids in children.values():
        kids.sort(key=lambda k: nodes[k]["name"].lower())
    tree_roots = [k for k in core if parent.get(k, 0) is None] +                  [k for k, p in parent.items() if p is None and k not in core]

    width, height, rows_of = {}, {}, {}

    def pack(items):
        """items = [(breite_in_slots, hoehe_px, id)] -> Zeilen, die höchstens MAX_SLOTS breit werden."""
        rows, cur, used = [], [], 0
        for item in items:
            if cur and used + item[0] > MAX_SLOTS:
                rows.append(cur)
                cur, used = [], 0
            cur.append(item)
            used += item[0]
        if cur:
            rows.append(cur)
        return rows

    def measure(k):
        kids = children[k]
        leaves = [c for c in kids if not children[c]]
        subs = [c for c in kids if children[c]]
        for c in subs:
            measure(c)
        items = []
        if leaves:
            cols = min(len(leaves), LEAF_COLS)
            items.append((cols, ((len(leaves) - 1) // cols) * LEAF_STEP_Y + STEP_Y, ("leaves", leaves)))
        items += [(width[c], height[c], ("sub", c)) for c in subs]
        rows = pack(items)
        rows_of[k] = rows
        width[k] = max([sum(i[0] for i in r) for r in rows] + [1])
        height[k] = STEP_Y + sum(max(i[1] for i in r) for r in rows)

    slot = W + GAP_X
    pos = {}
    row0 = 80 + (STEP_Y if top else 0)

    def place(k, x0, y):
        pos[k] = (int((x0 + width[k] / 2 - 0.5) * slot), y)
        ry = y + STEP_Y
        for row in rows_of[k]:
            x = x0
            for w, h, (kind, what) in row:
                if kind == "leaves":
                    cols = min(len(what), LEAF_COLS)
                    for i, c in enumerate(what):
                        pos[c] = (int((x + i % cols) * slot), ry + (i // cols) * LEAF_STEP_Y)
                else:
                    place(what, x, ry)
                x += w
            ry += max(i[1] for i in row)

    for r in tree_roots:
        measure(r)
    x, y, row_h, used = 0, row0, 0, 0
    for r in tree_roots:
        if used and used + width[r] > MAX_SLOTS * 2:
            y += row_h
            x, row_h, used = 0, 0, 0
        place(r, x, y)
        x += width[r] + 1
        used += width[r] + 1
        row_h = max(row_h, height[r])
    if top:
        total = max(x - 1, TOP_SLOTS)
        want = {}
        for k in top:
            xs = [pos[n][0] for n in adj[k] if n in pos]
            want[k] = sum(xs) / len(xs) if xs else 0
        row, last, y = [], -10**9, 80
        for k in sorted(top, key=lambda k: (want[k], nodes[k]["name"].lower())):
            px = max(int(want[k]), last + slot)
            if px > total * slot:        # Reihe voll: neue Reihe darüber
                y -= STEP_Y // 2
                px, last = int(want[k]), -10**9
            pos[k] = (px, y)
            last = px
        low = min(p[1] for p in pos.values())
        if low < 40:                     # nach unten schieben, falls Zeilen oberhalb liegen
            shift = 80 - low
            pos = {k: (p[0], p[1] + shift) for k, p in pos.items()}
    return pos


def _edge_style(pa, pb, width):
    """Rechtwinklige Linie: von unten nach oben, bei gleicher Höhe seitlich."""
    base = f"edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;endArrow=none;html=1;strokeColor=#555555;strokeWidth={width};"
    if abs(pb[1] - pa[1]) > H // 2:
        up, down = (pa, pb) if pa[1] < pb[1] else (pb, pa)
        first = pa[1] < pb[1]     # Quelle liegt oben
        return base + ("exitX=0.5;exitY=1;entryX=0.5;entryY=0;" if first else "exitX=0.5;exitY=0;entryX=0.5;entryY=1;")
    if pa[0] <= pb[0]:
        return base + "exitX=1;exitY=0.5;entryX=0;entryY=0.5;"
    return base + "exitX=0;exitY=0.5;entryX=1;entryY=0.5;"


def page_xml(page_id, tab, title, nodes, links, pos, gui_url, edge_text=None):
    """Eine draw.io-Seite. Knoten mit "page" verlinken auf eine andere Seite statt auf Checkmk."""
    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>',
             f'<mxCell id="title" value={quoteattr(title)} style="text;html=1;fontSize=18;fontStyle=1;" '
             'vertex="1" parent="1"><mxGeometry x="0" y="0" width="900" height="30" as="geometry"/></mxCell>']
    ids = {k: f"n{i}" for i, k in enumerate(sorted(nodes))}
    for k, node in nodes.items():
        label = node["name"] + (f"<br><font style='font-size:10px;font-weight:normal'>{node['ip']}</font>" if node["ip"] else "")
        geo = f'<mxGeometry x="{pos[k][0]}" y="{pos[k][1]}" width="{W}" height="{H}" as="geometry"/>'
        style = STYLE[node["kind"]]
        if node.get("start"):
            style += "strokeWidth=5;strokeColor=#000000;dashed=0;"
        cell = f'<mxCell style="{style}" vertex="1" parent="1">{geo}</mxCell>'
        url = ""
        if node.get("page"):
            url = "data:page/id," + node["page"]
        elif node["known"]:
            url = gui_url + "index.py?start_url=" + quote(f"view.py?view_name=host&host={node['name']}", safe="")
        if url:
            cells.append(f'<UserObject id="{ids[k]}" label={quoteattr(label)} link={quoteattr(url)}>{cell}</UserObject>')
        else:
            cells.append(cell.replace("<mxCell ", f'<mxCell id="{ids[k]}" value={quoteattr(label)} ', 1))
    for i, (pair, ports) in enumerate(sorted(links.items())):
        a, b = pair
        middle = (edge_text or {}).get(pair, "")
        width = 3 if len(ports) > 1 else 1
        cells.append(f'<mxCell id="e{i}" value={quoteattr(middle)} style="{_edge_style(pos[a], pos[b], width)}" '
                     f'edge="1" parent="1" source="{ids[a]}" target="{ids[b]}"><mxGeometry relative="1" as="geometry"/></mxCell>')
        if edge_text is not None:
            continue
        for end, offset in ((0, -0.7), (1, 0.7)):
            text = sorted({p[end] for p in ports})
            if not text or b.startswith("macs:"):
                continue
            if len(text) > 3:
                text = text[:3] + [f"+{len(text) - 3}"]
            cells.append(f'<mxCell id="e{i}p{end}" value={quoteattr("<br>".join(text))} '
                         'style="edgeLabel;html=1;fontSize=9;labelBackgroundColor=#ffffff;" vertex="1" connectable="0" '
                         f'parent="e{i}"><mxGeometry x="{offset}" relative="1" as="geometry"><mxPoint as="offset"/></mxGeometry></mxCell>')
    return (f'<diagram id="{page_id}" name={quoteattr(tab)}><mxGraphModel grid="1" gridSize="10" page="0">'
            '<root>' + "".join(cells) + "</root></mxGraphModel></diagram>")


def name_parts(key):
    """Namensteile hinter Gerätetyp und Land/Standort: sw-de-ber-lab-east-17 -> [lab, east, 17]."""
    parts = key.split("-")[1:]
    if len(parts) > 2 and parts[0] in COUNTRIES:
        return parts[2:]
    return parts[1:]


def assign_areas(linked, links):
    """Bereich je verbundenem lokalem Host: Switches nach Namen, alle anderen nach ihrem Switch."""
    switches = [k for k in linked if k.startswith("sw")]
    area = {}
    for k in switches:
        if CORE.search(k):
            area[k] = "Kern"
        else:
            parts = name_parts(k)
            first = parts[0] if parts else ""
            if not re.search(r"[a-z]", first):
                # sw-bb11-1, sw-core12: der Teil hinter "sw" ist der Bereich
                tokens = k.split("-")
                first = re.sub(r"[\d_.]+$", "", tokens[1]) if len(tokens) > 1 else ""
            area[k] = first if re.search(r"[a-z]", first) and first not in COUNTRIES else "Sonstige"

    sizes = Counter(area.values())
    for k, name in list(area.items()):
        if name not in ("Kern", "Sonstige") and sizes[name] > MAX_AREA:
            parts = name_parts(k)
            sub = re.sub(r"[\d_.]+$", "", parts[1]) if len(parts) > 1 else ""
            area[k] = f"{name}-{sub}" if sub else f"{name} übrige"

    # Endgeräte usw. dem Bereich des Nachbarn zuordnen
    adj = defaultdict(set)
    for a, b in links:
        adj[a].add(b)
        adj[b].add(a)
    frontier = sorted(area)
    while frontier:
        nxt = []
        for k in frontier:
            for n in sorted(adj[k]):
                if n in linked and n not in area:
                    area[n] = area[k]
                    nxt.append(n)
        frontier = nxt
    for k in linked:
        area.setdefault(k, "Sonstige")
    # zu große Bereiche entlang der Verbindungen teilen (Tiefensuche, zusammenhängende Stücke)
    sizes = Counter(area.values())
    used_labels = set(sizes)
    origin = {}

    def split_big():
        def page_size(members):
            """Kästen auf der Seite: eigene + einzeln gezeichnete Nachbarn + ein Verweiskasten je fremdem Bereich."""
            neighbours = set().union(*(adj[k] for k in members)) - members
            foreign = {area[n] for n in neighbours if n in area}
            return len(members) + len(neighbours - set(area)) + len(foreign)

        sizes = Counter(area.values())
        for name, count in list(sizes.items()):
            if name == "Kern":
                continue
            members = {k for k, a in area.items() if a == name}
            total = page_size(members)
            if total <= MAX_BOXES:
                continue
            seen, order = set(), []

            def walk(k):
                stack = [k]
                while stack:
                    cur = stack.pop()
                    if cur in seen:
                        continue
                    seen.add(cur)
                    order.append(cur)
                    stack += sorted((n for n in adj[cur] & members if n not in seen),
                                    key=lambda n: (-len(adj[n] & members), n), reverse=True)

            for k in sorted(members, key=lambda k: (not k.startswith("sw"), -len(adj[k] & members), k)):
                walk(k)
            parts = max(2, -(-total // MAX_BOXES))
            size = -(-len(order) // parts)
            for i in range(parts):
                chunk = order[i * size:(i + 1) * size]
                sw = [k for k in chunk if k.startswith("sw")]
                short = "-".join(name_parts(sw[0])) if sw else ""
                short = short if len(short) <= MAX_NAME else short[:MAX_NAME - 1] + "…"
                label = f"Umfeld {short}" if short else f"{name} ({i + 1}/{parts})"
                if label in used_labels:
                    label = f"{label} ({i + 1}/{parts})"
                used_labels.add(label)
                origin[label] = name
                for k in chunk:
                    area[k] = label
    split_big()
    # erst jetzt zusammenfassen: zählt mit allem, was an den Switches hängt
    sizes = Counter(area.values())
    for k, name in list(area.items()):
        if name != "Kern" and sizes[name] < MIN_AREA:
            parent = re.split(r"[- ]", name)[0]
            area[k] = f"{parent} übrige" if parent != name else "Sonstige"
    split_big()          # Sammelseiten ("... übrige", "Sonstige") können erst jetzt zu groß sein
    return area, origin


def overview_layout(areas, with_outside):
    """Raster: Kern oben, Bereiche darunter zu je vier, Nachbarstandorte ganz unten."""
    step_x, step_y, per_row = W + 90, H + 150, 4
    rest = [a for a in areas if a != "Kern"]
    width = max(min(len(rest), per_row), 1) * step_x
    pos = {}
    y = 80
    if "Kern" in areas:
        pos["Kern"] = ((width - W) // 2, y)
        y += step_y
    for i in range(0, len(rest), per_row):
        row = rest[i:i + per_row]
        offset = (width - len(row) * step_x) // 2
        for j, name in enumerate(row):
            pos[name] = (offset + j * step_x + (step_x - W) // 2, y + (j % 2) * 60)
        y += step_y
    if with_outside:
        pos["__outside"] = ((width - W) // 2, y + 40)
    return pos


def split_pages(title, nodes, links, local, gui_url):
    table = _abbrev()
    show = lambda text: pretty(text, table)
    """Übersicht, je Bereich eine Seite, am Ende die Hosts ohne Verbindung."""
    connected = {k for pair in links for k in pair}
    linked = local & connected
    lonely = sorted(local - connected, key=lambda k: nodes[k]["name"].lower())
    area, origin = assign_areas(linked, links)
    members = defaultdict(set)
    for k, name in area.items():
        members[name].add(k)
    order = sorted(members, key=lambda n: (n != "Kern", origin.get(n, n) == "Sonstige", origin.get(n, n).lower(), n.lower()))
    page_id = {name: f"area{i}" for i, name in enumerate(order)}
    pages = []

    # Übersicht
    over = {}
    for name in order:
        down = sum(nodes[k]["kind"] == "down" for k in members[name])
        count = len(members[name])
        text = f"{show(name)}<br>{count} {'Gerät' if count == 1 else 'Geräte'}" + (f", {down} DOWN" if down else "")
        over[name] = {"name": text, "ip": "", "kind": "down" if down else "up", "known": False, "page": page_id[name]}
    outside = {k for pair in links for k in pair if k not in local and NETDEV.match(nodes[k]["name"])}
    if outside:
        over["__outside"] = {"name": f"Außerhalb des Standorts<br>{len(outside)} Geräte", "ip": "", "kind": "ext", "known": False}
    counts = Counter()
    for a, b in links:
        ends = [area.get(k) or ("__outside" if k in outside else None) for k in (a, b)]
        if all(ends) and ends[0] != ends[1]:
            counts[tuple(sorted(ends))] += 1
    over_links = {pair: set(range(n)) for pair, n in counts.items()}
    if over:
        pages.append(page_xml("overview", "Übersicht", f"{title} – Übersicht", over, over_links,
                              layout(over, over_links, set(over) - {"__outside"}, roots=["Kern"] if "Kern" in over else None), gui_url,
                              edge_text={pair: str(n) if n > 1 else "" for pair, n in counts.items()}))

    # Bereiche
    for name in order:
        own = members[name]
        sub, sub_links = {}, {}
        groups = defaultdict(set)       # fremder Bereich -> Geräte dort, die an diesen Bereich angebunden sind
        for pair, ports in links.items():
            a, b = pair
            if a not in own and b not in own:
                continue
            if a in own and b in own:
                sub_links[pair] = ports
                continue
            mine, other = (a, b) if a in own else (b, a)
            flip = a not in own
            pairs = {(p[1], p[0]) if flip else p for p in ports}   # (Port bei mir, Port beim Nachbarn)
            if other in area:
                groups[area[other]].add(other)
                end = "grp:" + area[other]
            else:
                end = other
            sub_links.setdefault((mine, end), set()).update(pairs)
        for k in own:
            sub[k] = nodes[k]
        for k in {k for pair in sub_links for k in pair} - own:
            if k.startswith("grp:"):
                other_area = k[4:]
                count = len(groups[other_area])
                sub[k] = {"name": f"→ {show(other_area)}<br>{count} {'Gerät' if count == 1 else 'Geräte'}", "ip": "",
                          "kind": "ext", "known": False, "page": page_id[other_area]}
            else:
                sub[k] = nodes[k]
        pages.append(page_xml(page_id[name], show(name), f"{title} – Bereich {show(name)}", sub, sub_links,
                              layout(sub, sub_links, own), gui_url))

    if lonely:
        grid = {k: nodes[k] for k in lonely}
        pos = {k: ((i % 8) * (W + 20), 60 + (i // 8) * (H + 20)) for i, k in enumerate(lonely)}
        pages.append(page_xml("lonely", f"Ohne Verbindung ({len(lonely)})",
                              f"{title} – Hosts ohne LLDP-Verbindung", grid, {}, pos, gui_url))
    return pages


def export(query, group, gui_url, topology, all_endpoints=False, one_page=False, start=None, depth=2):
    """Liefert den Inhalt der .drawio-Datei als Text."""
    stamp = datetime.fromtimestamp(os.path.getmtime(topology)).strftime("%d.%m.%Y %H:%M")
    if start:
        start = start.lower()
        nodes, links, local = collect(query, None, topology, all_endpoints, start, depth)
        title = (f"{nodes[start]['name']} + {depth} {'Ebene' if depth == 1 else 'Ebenen'}"
                 f" – LLDP-Topologie, Stand {stamp}")
        pos = layout(nodes, links, set(nodes), roots=[start])
        page = page_xml("all", "Topologie", title, nodes, links, pos, gui_url)
        return '<mxfile host="checkmk">' + page + "</mxfile>"
    nodes, links, local = collect(query, group, topology, all_endpoints)
    alias = dict(query("GET hostgroups\nColumns: name alias\n"))
    title = f"{alias.get(group, group)} – LLDP-Topologie, Stand {stamp}"
    if one_page or len(nodes) <= SPLIT_FROM:
        pages = [page_xml("all", "Topologie", title, nodes, links, layout(nodes, links, local), gui_url)]
    else:
        pages = split_pages(title, nodes, links, local, gui_url)
    return '<mxfile host="checkmk">' + "".join(pages) + "</mxfile>"
