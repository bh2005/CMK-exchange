#!/usr/bin/env python3
"""Erzeugt aus einer Checkmk-Hostgruppe oder einem Host-Label ein OrbVis-Board als Startpunkt.

Aufruf als Site-User:

    orbvis_board_generator.py --hostgroup standort-a --name standort_a --title "Standort A"
    orbvis_board_generator.py --label location:site-a --name site_a --dry-run

Die Hosts werden nach Klassen (Router, Firewall, Switches, ...) in Blöcken angeordnet,
Switches zusätzlich nach dem Namensteil hinter dem gemeinsamen Präfix. Große Klassen
(und Access Points) werden zu einem einzigen Sammelobjekt (dynamische Gruppe)
zusammengefasst. Danach wird das Board in OrbVis von Hand verschoben.
"""

import argparse
import collections
import json
import os
import pathlib
import re
import socket
import sys
import urllib.error
import urllib.request

# (Titel, Regex auf den Hostnamen, immer zusammenfassen). Reihenfolge = Priorität.
DEFAULT_CLASSES = [
    ("Router und Gateways", r"^(rt|r|gw|router)[-_]", False),
    ("Firewalls", r"^(fw|fg|firewall)[-_]?", False),
    ("WLAN-Controller", r"^wlc", False),
    ("Access Points", r"^(ap|apx)[-_]", True),
    ("Switches", r"^(sw|switch)[-_]", False),
    ("USV", r"^(usv|ups)[-_]?", False),
    ("Umgebung", r"^env[-_]", False),
]
OTHER = "Server und Sonstige"

CELL_W, CELL_H, COLS = 180, 56, 3
BLOCK_W, GAP, MARGIN, TOP = CELL_W * COLS, 40, 30, 90
BLOCK_COLUMNS = 3
ICON_INSET = 75  # Platz für die unter dem Symbol zentrierte Beschriftung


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


def select_hosts(args) -> list[str]:
    if args.hostgroup:
        query = f"GET hosts\nColumns: name\nFilter: groups >= {args.hostgroup}"
    else:
        key, value = args.label.split(":", 1)
        query = f"GET hosts\nColumns: name\nFilter: labels = '{key}' '{value}'"
    return sorted((row[0] for row in livestatus(query)), key=natural)


def common_prefix(names: list[str]) -> list[str]:
    """Längster Namensanfang (in Teilen), den mindestens 80 % der Namen teilen."""
    parts = [re.split(r"[-_]", n.lower()) for n in names]
    prefix: list[str] = []
    while parts:
        depth = len(prefix)
        counts = collections.Counter(p[depth] for p in parts if len(p) > depth + 1 and p[:depth] == prefix)
        if not counts:
            break
        token, number = counts.most_common(1)[0]
        if number < 0.8 * len(parts):
            break
        prefix.append(token)
    return prefix


def short_name(name: str, prefix: list[str]) -> str:
    parts = re.split(r"([-_])", name)
    if prefix and [p.lower() for p in parts[::2][: len(prefix)]] == prefix:
        rest = "".join(parts[2 * len(prefix) :])
        return rest or name
    return name


def split_switches(names: list[str]) -> list[tuple[str, list[str]]]:
    prefix = common_prefix(names)
    groups: dict[str, list[str]] = collections.defaultdict(list)
    for name in names:
        parts = re.split(r"[-_]", name.lower())
        token = parts[len(prefix)] if len(parts) > len(prefix) + 1 and parts[: len(prefix)] == prefix else ""
        groups["" if token.isdigit() else token].append(name)
    named = {k: v for k, v in groups.items() if k and len(v) >= 3}
    rest = sorted((n for k, v in groups.items() if k not in named for n in v), key=natural)
    blocks = [(f"Switches {k.upper()}", v) for k, v in sorted(named.items())]
    if rest:
        blocks.append(("Switches" if not named else "Switches weitere", rest))
    return blocks


def classify(hosts: list[str], classes: list) -> list[tuple[str, list[str], bool]]:
    found: dict[str, list[str]] = collections.defaultdict(list)
    for host in hosts:
        title = next((t for t, rx, _ in classes if re.search(rx, host, re.I)), OTHER)
        found[title].append(host)
    blocks = []
    for title, _, collapse in [*classes, (OTHER, "", False)]:
        names = found.get(title)
        if not names:
            continue
        if title == "Switches" and not collapse:
            blocks += [(t, n, False) for t, n in split_switches(names)]
        else:
            blocks.append((title, names, collapse))
    return blocks


def textbox(ident: str, text: str, x: int, y: int, width: int, size: int) -> dict:
    return {
        "id": ident, "type": "textbox", "x": x, "y": y,
        "textbox_width": width, "textbox_height": size + 14,
        # heller Hintergrund: im Modus nagvis_classic ist die Schrift immer dunkel
        "textbox_background": "#dce3e8", "textbox_border": "#9aa8b3",
        "label": {"show": True, "text": text, "size": size, "color": "#000000", "background": "transparent"},
    }


def dyngroup_filter(names: list[str]) -> str:
    lines = [f"Filter: name = {n}" for n in names]
    if len(lines) > 1:
        lines.append(f"Or: {len(names)}")
    return "\n".join(lines) + "\n"


def build_board(args, hosts: list[str], classes: list) -> dict:
    prefixes: dict[str, list[str]] = {}
    blocks = classify(hosts, classes)
    width = MARGIN * 2 + BLOCK_COLUMNS * BLOCK_W + (BLOCK_COLUMNS - 1) * GAP
    objects = [textbox("title", args.title or args.name, MARGIN, 20, width - 2 * MARGIN, 18)]
    heights = [TOP] * BLOCK_COLUMNS
    for index, (title, names, collapse) in enumerate(blocks):
        collapse = collapse or len(names) > args.max_block
        column = heights.index(min(heights))
        x, y = MARGIN + column * (BLOCK_W + GAP), heights[column]
        objects.append(textbox(f"head{index}", f"{title} ({len(names)})", x, y, BLOCK_W - 10, 13))
        y += 44
        prefix = prefixes.setdefault(title, common_prefix(names) if len(names) > 1 else [])
        label = {"show": True, "x": 0, "y": 24, "size": 11, "color": "#000000", "background": "#ffffff"}
        if collapse:
            objects.append({
                "id": f"dyn{index}", "type": "dyngroup", "x": x + ICON_INSET, "y": y,
                "object_types": "host", "object_filter": dyngroup_filter(names),
                "label": {**label, "text": f"alle {len(names)} {title}"},
            })
            heights[column] = y + CELL_H + GAP
            continue
        for position, host in enumerate(names):
            objects.append({
                "id": f"h{index}_{position}", "type": "host", "host_name": host,
                "x": x + ICON_INSET + (position % COLS) * CELL_W, "y": y + (position // COLS) * CELL_H,
                "label": {**label, "text": short_name(host, prefix)[:28]},
                "display": {"mode": "icon"},
            })
        heights[column] = y + ((len(names) - 1) // COLS + 1) * CELL_H + GAP
    return {
        "name": args.name, "alias": args.title or args.name, "connection_id": args.connection,
        "view": {"type": "static"}, "render_mode": "nagvis_classic", "icon_size": 22,
        "background_color": "#ffffff", "canvas_width": width, "canvas_height": max(heights) + MARGIN,
        "objects": objects,
    }


def api(base: str, path: str, data=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(
        base + path, data=None if data is None else json.dumps(data).encode(), headers=headers
    )
    # OrbVis lauscht lokal: ohne Proxy
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=120) as response:
        return json.load(response)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--hostgroup")
    what.add_argument("--label", metavar="KEY:VALUE")
    parser.add_argument("--name", required=True, help="Board-Name (Buchstaben, Ziffern, _ und -)")
    parser.add_argument("--title", help="Anzeigename")
    parser.add_argument("--classes", type=pathlib.Path, help='JSON-Liste [["Titel", "Regex", false], ...]')
    parser.add_argument("--exclude", action="append", default=[], metavar="REGEX",
                        help="Hosts mit passendem Namen weglassen (mehrfach möglich)")
    parser.add_argument("--max-block", type=int, default=60, help="größere Klassen zusammenfassen")
    parser.add_argument("--connection", default="live_1")
    parser.add_argument("--url", default="http://127.0.0.1:8420/api/v1")
    parser.add_argument("--user", default="automation", help="Checkmk-Benutzer für die OrbVis-API")
    parser.add_argument("--overwrite", action="store_true", help="vorhandenes Board ersetzen (verwirft Handarbeit)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.name):
        parser.error("--name darf nur Buchstaben, Ziffern, _ und - enthalten")

    classes = DEFAULT_CLASSES
    if args.classes:
        classes = [tuple(c) for c in json.loads(args.classes.read_text(encoding="utf-8"))]
    hosts = select_hosts(args)
    if args.exclude:
        skipped = [h for h in hosts if any(re.search(rx, h, re.I) for rx in args.exclude)]
        hosts = [h for h in hosts if h not in skipped]
        print(f"Ausgeblendet: {len(skipped)} Hosts" + (": " + ", ".join(skipped[:10]) if skipped else ""))
    if not hosts:
        print("Keine Hosts gefunden", file=sys.stderr)
        return 1
    board = build_board(args, hosts, classes)
    for obj in board["objects"]:
        if obj["id"].startswith("head"):
            print(" ", obj["label"]["text"])
    print(f"{len(hosts)} Hosts, {len(board['objects'])} Objekte, {board['canvas_width']}x{board['canvas_height']}")
    if args.dry_run:
        return 0

    secret = os.environ.get("ORBVIS_PASSWORD")
    if not secret:
        path = pathlib.Path(os.environ["OMD_ROOT"]) / "var/check_mk/web" / args.user / "automation.secret"
        secret = path.read_text(encoding="utf-8").strip()
    try:
        token = api(args.url, "/auth/login", {"username": args.user, "password": secret})["access_token"]
        query = "?overwrite=true" if args.overwrite else ""
        api(args.url, "/boards/import" + query, board, token)
    except urllib.error.HTTPError as exc:
        print(f"OrbVis-API: {exc.code} {exc.read().decode()[:600]}", file=sys.stderr)
        return 1
    print(f"Board '{args.name}' angelegt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
