#!/usr/bin/env python3
"""Erzeugt aus den LLDP-/CDP-Nachbarn im Checkmk-Inventar ein OrbVis-Board.

Aufruf als Site-User:

    orbvis_automap.py --start sw-core-01 --depth 2 --name map_core --dry-run
    orbvis_automap.py --start sw-core-01 --start sw-core-02 --depth 3 --name map_core --user automation

Ausgehend von einem oder mehreren Startpunkten werden die Nachbarn bis zur gewählten
Tiefe gesammelt, in Ebenen angeordnet und mit Linien verbunden, die an den Symbolen
haften. Findet sich zum Port ein Interface-Service, zeigt die Linie dessen Zustand und
Auslastung.
"""

import argparse
import collections
import json
import os
import pathlib
import re
import socket
import sys

from orbvis_publish import publish

CELL_W, ROW_H, LAYER_GAP, MARGIN, TOP = 150, 90, 80, 90, 100


def natural(name: str):
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", name.lower())]


def livestatus(query: str) -> list:
    path = os.path.join(os.environ["OMD_ROOT"], "tmp/run/live")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.connect(path)
        sock.sendall((query.rstrip("\n") + "\nOutputFormat: json\n\n").encode())
        sock.shutdown(socket.SHUT_WR)
        data = b"".join(iter(lambda: sock.recv(65536), b""))
    return json.loads(data or b"[]")


def plain(name: str) -> str:
    """Nachbarname vergleichbar machen: Zusatz in Klammern und Domain entfernen."""
    name = re.sub(r"\(.*?\)", "", str(name or "")).strip().lower()
    if re.fullmatch(r"[\d.]+", name):
        return name
    return name.split(".")[0]


def port_key(name: str) -> str:
    """Portnamen vergleichbar machen: ``GigabitEthernet0/3`` und ``Gi0/3`` sind gleich."""
    name = str(name or "").strip().lower().replace(" ", "")
    for long, short in (("tengigabitethernet", "te"), ("twentyfivegige", "twe"), ("fortygigabitethernet", "fo"),
                        ("hundredgige", "hu"), ("gigabitethernet", "gi"), ("fastethernet", "fa"),
                        ("port-channel", "po"), ("ethernet", "eth")):
        if name.startswith(long):
            return short + name[len(long):]
    return name


def interface_indexes(table: list) -> dict:
    """``Portbezeichnung -> Interface-Index`` aus der Inventar-Tabelle."""
    found: dict[str, int] = {}
    for field in ("name", "description", "alias"):  # Name ist am zuverlässigsten
        for row in table:
            key = port_key(row.get(field))
            if key and isinstance(row.get("index"), int):
                found.setdefault(key, row["index"])
    return found


def interface_services(hosts: list) -> dict:
    """``Host -> {Item: Servicename}`` aller Interface-Services mit Durchsatzwerten."""
    result: dict = {}
    for host in hosts:
        rows = livestatus(f"GET services\nColumns: description perf_data\nFilter: host_name = {host}\n"
                          "Filter: description ~ ^Interface ")
        result[host] = {d[len("Interface "):]: d for d, perf in rows if "in=" in perf and "out=" in perf}
    return result


def find_service(port: str, indexes: dict, services: dict) -> str | None:
    key = port_key(port)
    index = indexes.get(key)
    for item, description in services.items():
        if index is not None and item.split()[0].isdigit() and int(item.split()[0]) == index:
            return description
        if port_key(item) == key:
            return description
    return None


def read_inventory(directory: pathlib.Path, hosts: set) -> tuple[dict, list, dict]:
    """Liefert ``(Eigenname -> Host, [(Host, Nachbarzeile)], Host -> Port-Indizes)``."""
    own_names: dict[str, str] = {}
    ports: dict[str, dict] = {}
    rows: list[tuple[str, dict]] = []
    for host in hosts:
        try:
            tree = json.loads((directory / f"{host}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        net = tree.get("Nodes", {}).get("networking", {}).get("Nodes", {})
        ports[host] = interface_indexes(net.get("interfaces", {}).get("Table", {}).get("Rows", []))
        for protocol in ("lldp_cache", "cdp_cache"):
            node = net.get(protocol, {})
            local = node.get("Attributes", {}).get("Pairs", {}).get("local_name")
            if local:
                own_names.setdefault(plain(local), host)
            table = node.get("Nodes", {}).get("neighbors", {}).get("Table", {}).get("Rows", [])
            rows += [(host, row) for row in table]
    return own_names, rows, ports


def build_graph(rows: list, own_names: dict, hosts: dict) -> tuple[dict, dict]:
    """Ungerichteter Graph ``Host -> {Nachbar: {Ports}}`` und nicht zugeordnete Nachbarn."""
    by_name = {plain(h): h for h in hosts}
    by_address: dict[str, str] = {}
    for host, address in hosts.items():
        if address and address not in ("0.0.0.0", "127.0.0.1"):
            by_address.setdefault(address, host)
    graph: dict = collections.defaultdict(lambda: collections.defaultdict(set))
    unknown: dict = collections.defaultdict(set)
    for host, row in rows:
        name = plain(row.get("neighbor_name"))
        other = by_name.get(name) or own_names.get(name) or by_address.get(str(row.get("neighbor_address", "")))
        if not other:
            if name:
                unknown[host].add(name)
            continue
        if other == host:
            continue
        port, remote = str(row.get("local_port", "")), str(row.get("neighbor_port", ""))
        graph[host][other].add(port)
        graph[other][host].add(remote)
    return graph, unknown


def walk(graph: dict, starts: list, depth: int, allowed, max_nodes: int) -> tuple[dict, dict, bool]:
    """Breitensuche: ``Host -> Ebene``, ``Host -> Vorgänger`` und ob abgeschnitten wurde."""
    level, parent = dict.fromkeys(starts, 0), dict.fromkeys(starts)
    queue, truncated = collections.deque(starts), False
    while queue:
        host = queue.popleft()
        if level[host] >= depth:
            continue
        for other in sorted(graph.get(host, {}), key=natural):
            if other in level or not allowed(other):
                continue
            if len(level) >= max_nodes:
                truncated = True
                continue
            level[other], parent[other] = level[host] + 1, host
            queue.append(other)
    return level, parent, truncated


def layout(level: dict, parent: dict, per_row: int, min_width: int, min_height: int) -> tuple[dict, int, int]:
    """Ebenen von oben nach unten, verteilt auf mindestens ``min_width`` x ``min_height``."""
    layers: dict[int, list[str]] = collections.defaultdict(list)
    order: dict[str, int] = {}
    for depth in sorted(set(level.values())):
        names = [h for h, d in level.items() if d == depth]
        # Kinder in der Reihenfolge ihrer Vorgänger, damit sich Linien wenig kreuzen
        names.sort(key=lambda h: (order.get(parent[h], 0), natural(h)))
        for index, host in enumerate(names):
            order[host] = index
        layers[depth] = names
    widest = min(per_row, max(len(v) for v in layers.values()))
    width = max(min_width, MARGIN * 2 + widest * CELL_W + CELL_W // 3)
    cell = (width - 2 * MARGIN - CELL_W // 3) // max(widest, 1)  # Breite ausnutzen
    rows = [(depth, start // per_row, layers[depth][start : start + per_row])
            for depth in sorted(layers) for start in range(0, len(layers[depth]), per_row)]
    # Höhe ausnutzen: Abstände strecken, bis die Mindesthöhe erreicht ist
    gaps = [LAYER_GAP + ROW_H if number == 0 else ROW_H for _, number, _ in rows[1:]]
    available = min_height - TOP - MARGIN
    factor = max(1.0, available / sum(gaps)) if gaps else 1.0
    position, y = {}, float(TOP)
    for index, (depth, number, row) in enumerate(rows):
        if index:
            y += gaps[index - 1] * factor
        step = min(cell * 4, (width - 2 * MARGIN) // len(row)) if depth == 0 else cell
        left = (width - len(row) * step) // 2
        shift = (number % 2) * (cell // 3)  # Zeilen leicht versetzen
        for column, host in enumerate(row):
            position[host] = (left + column * step + step // 2 + shift - 11, int(y))
    return position, int(width), int(max(min_height, y + MARGIN))


def build_board(args, graph: dict, level: dict, parent: dict, ports: dict, services: dict) -> dict:
    position, width, height = layout(level, parent, args.per_row, args.min_width, args.min_height)
    ident = {host: f"h{n}" for n, host in enumerate(sorted(level, key=natural))}
    objects = [{
        "id": "title", "type": "textbox", "x": 30, "y": 20,
        "textbox_width": width - 60, "textbox_height": 32,
        "textbox_background": "#dce3e8", "textbox_border": "#9aa8b3",
        "label": {"show": True, "size": 16, "color": "#000000", "background": "transparent",
                  "text": args.title or f"Automap {', '.join(args.start)}, Tiefe {args.depth}"},
    }]
    done = set()
    for host in sorted(level, key=natural):
        for other in graph.get(host, {}):
            pair = frozenset((host, other))
            if other not in level or pair in done:
                continue
            if args.tree_only and parent.get(host) != other and parent.get(other) != host:
                continue
            done.add(pair)
            links = max(len(graph[host][other]), len(graph[other][host]))
            # Service am Ende, das näher am Startpunkt liegt; sonst am anderen Ende
            source, target, service = host, other, None
            if not args.no_traffic:
                for near, far in ((host, other), (other, host)):
                    for port in sorted(graph[near][far], key=natural):
                        service = find_service(port, ports.get(near, {}), services.get(near, {}))
                        if service:
                            source, target = near, far
                            break
                    if service:
                        break
            (x1, y1), (x2, y2) = position[source], position[target]
            line = {
                "id": f"l{len(done)}", "type": "line", "z": 1,
                "x": x1 + 11, "y": y1 + 11, "x2": x2 + 11, "y2": y2 + 11,
                "start_ref": ident[source], "end_ref": ident[target],
                "line_style": "plain", "line_width": 5 if links > 1 else 3,
                "label": {"show": False},
            }
            if service:
                line.update({
                    "host_name": source, "service_description": service,
                    "line_style": "arrow_inward", "line_weather_color": True,
                    "line_perfdata_label": args.traffic_label,
                    "weathermap_metric": "in", "weathermap_metric_out": "out",
                })
            objects.append(line)
    for host, (x, y) in position.items():
        objects.append({
            "id": ident[host], "type": "host", "host_name": host, "x": x, "y": y, "z": 10,
            "display": {"mode": "icon"},
            "label": {"show": True, "text": host if len(host) <= 30 else "…" + host[-29:],
                      "x": 0, "y": 24, "size": 11, "color": "#000000", "background": "#ffffff"},
        })
    return {
        "name": args.name, "alias": args.title or f"Automap {args.start[0]}", "connection_id": args.connection,
        "view": {"type": "static"}, "render_mode": "nagvis_classic", "icon_size": 22,
        "background_color": "#ffffff", "canvas_width": width, "canvas_height": height,
        "objects": objects,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--start", required=True, action="append",
                        help="Startpunkt (mehrfach möglich, z. B. beide Core-Switches)")
    parser.add_argument("--depth", type=int, required=True, help="Anzahl der Sprünge vom Startpunkt")
    parser.add_argument("--name", help="Board-Name (nötig außer bei --dry-run)")
    parser.add_argument("--title")
    parser.add_argument("--exclude", action="append", default=[], metavar="REGEX",
                        help="Hosts weder anzeigen noch durchlaufen (mehrfach möglich)")
    parser.add_argument("--with-aps", action="store_true", help="Access Points mit aufnehmen")
    parser.add_argument("--ap-regex", default=r"^(ap|apx|w)[-_]")
    parser.add_argument("--tree-only", action="store_true", help="Querverbindungen weglassen")
    parser.add_argument("--traffic-label", choices=("bandwidth", "percent", "both", "none"), default="bandwidth")
    parser.add_argument("--no-traffic", action="store_true", help="Linien ohne Zustand und Auslastung")
    parser.add_argument("--max-nodes", type=int, default=150)
    parser.add_argument("--per-row", type=int, default=12)
    parser.add_argument("--min-width", type=int, default=1920, help="Mindestbreite der Fläche (Full HD)")
    parser.add_argument("--min-height", type=int, default=1080, help="Mindesthöhe der Fläche (Full HD)")
    parser.add_argument("--connection", default="live_1")
    parser.add_argument("--url", default="http://127.0.0.1:8420/api/v1")
    parser.add_argument("--user", default="automation")
    parser.add_argument("--overwrite", action="store_true", help="vorhandenes Board ersetzen (verwirft Handarbeit)")
    parser.add_argument("--keep-positions", action="store_true",
                        help="vorhandenes Board fortschreiben: Anordnung und eigene Objekte bleiben")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not args.dry_run and not re.fullmatch(r"[A-Za-z0-9_-]+", args.name or ""):
        parser.error("--name fehlt oder enthält andere Zeichen als Buchstaben, Ziffern, _ und -")

    hosts = dict(livestatus("GET hosts\nColumns: name address"))
    for start in args.start:
        if start not in hosts:
            similar = sorted((h for h in hosts if start.lower() in h.lower()), key=natural)[:10]
            print(f"Host '{start}' nicht gefunden. Ähnlich: {', '.join(similar) or '-'}", file=sys.stderr)
            return 1
    directory = pathlib.Path(os.environ["OMD_ROOT"]) / "var/check_mk/inventory"
    own_names, rows, ports = read_inventory(directory, set(hosts))
    graph, unknown = build_graph(rows, own_names, hosts)

    patterns = list(args.exclude) + ([] if args.with_aps else [args.ap_regex])

    def allowed(host: str) -> bool:
        return not any(re.search(p, host, re.I) for p in patterns)

    level, parent, truncated = walk(graph, args.start, args.depth, allowed, args.max_nodes)
    if len(level) == 1:
        print("Keine Nachbarn gefunden (LLDP/CDP-Inventar vorhanden?)", file=sys.stderr)
        return 1
    for depth in sorted(set(level.values())):
        names = sorted((h for h, d in level.items() if d == depth), key=natural)
        print(f"Ebene {depth}: {len(names)}  {', '.join(names[:8])}{' ...' if len(names) > 8 else ''}")
    missing = sorted({n for h in level if level[h] < args.depth for n in unknown.get(h, ())
                      if not any(re.search(p, n, re.I) for p in patterns)})
    print(f"Nachbarn ohne passenden Host: {len(missing)}  {', '.join(missing[:12])}{' ...' if len(missing) > 12 else ''}")
    if truncated:
        print(f"ACHTUNG: bei {args.max_nodes} Knoten abgeschnitten (--max-nodes)")
    args.name = args.name or "vorschau"
    services = {} if args.no_traffic else interface_services(sorted(level))
    board = build_board(args, graph, level, parent, ports, services)
    lines = sum(1 for o in board["objects"] if o["type"] == "line")
    bound = sum(1 for o in board["objects"] if o["type"] == "line" and o.get("service_description"))
    print(f"{len(level)} Hosts, {lines} Verbindungen, davon {bound} mit Auslastung, "
          f"{board['canvas_width']}x{board['canvas_height']}")
    return publish(args, board)


if __name__ == "__main__":
    sys.exit(main())
