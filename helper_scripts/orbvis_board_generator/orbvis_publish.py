"""Gemeinsames Hochladen der erzeugten Boards, auf Wunsch mit Erhalt der Handarbeit.

Gehört neben ``orbvis_board_generator`` und ``orbvis_automap``.
"""

import datetime
import hashlib
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

# von den Skripten erzeugte Objekte (auch die Kennungen früherer Versionen)
GENERATED = re.compile(r"^(gen_.*|title|head\d+|h\d+(_\d+)?|dyn\d+|l\d+)$")
NEW_CELL_W, NEW_ROW_H, NEW_PER_ROW = 150, 70, 10
ICON_MID = 11


def stable_id(kind: str, *parts: str) -> str:
    digest = hashlib.sha1("|".join(parts).encode()).hexdigest()[:12]
    return f"gen_{kind}_{digest}"


def _key(obj: dict, by_id: dict):
    """Woran ein erzeugtes Objekt beim nächsten Lauf wiedererkannt wird."""
    kind = obj.get("type")
    text = ((obj.get("label") or {}).get("text") or "")
    if kind == "host":
        return ("host", obj.get("host_name"))
    if kind == "textbox":
        if obj.get("id") in ("title", "gen_title"):
            return ("title",)
        return ("head", re.sub(r"\s*\(\d+\)$", "", text))
    if kind == "dyngroup":
        return ("dyn", re.sub(r"^alle \d+ ", "", text))
    ends = [by_id.get(obj.get(ref) or "", {}).get("host_name") for ref in ("start_ref", "end_ref")]
    if all(ends):
        return ("line", frozenset(ends))
    return None


def _with_stable_ids(board: dict) -> dict:
    """Kennungen vergeben, die unabhängig von der Reihenfolge der Hosts gleich bleiben."""
    by_id = {o["id"]: o for o in board["objects"]}
    mapping = {}
    for obj in board["objects"]:
        key = _key(obj, by_id)
        if key is None:
            continue
        if key == ("title",):
            mapping[obj["id"]] = "gen_title"
        else:
            parts = sorted(key[1]) if key[0] == "line" else [str(key[1])]
            mapping[obj["id"]] = stable_id(key[0], *parts)
    for obj in board["objects"]:
        obj["id"] = mapping.get(obj["id"], obj["id"])
        for ref in ("start_ref", "end_ref"):
            if obj.get(ref):
                obj[ref] = mapping.get(obj[ref], obj[ref])
    return board


def merge(old: dict, new: dict) -> tuple[dict, dict]:
    """Neues Board auf das vorhandene aufsetzen: Positionen und eigene Objekte bleiben."""
    old_by_id = {o["id"]: o for o in old.get("objects", [])}
    new_by_id = {o["id"]: o for o in new["objects"]}
    manual = [dict(o) for o in old.get("objects", []) if not GENERATED.match(o["id"])]
    known = {}
    for obj in old.get("objects", []):
        if GENERATED.match(obj["id"]):
            key = _key(obj, old_by_id)
            if key is not None:
                known.setdefault(key, obj)
    manual_hosts = {o.get("host_name"): o["id"] for o in manual if o.get("type") == "host"}

    objects, added, replaced = [], [], {}
    for obj in new["objects"]:
        key = _key(obj, new_by_id)
        if obj.get("type") == "host" and obj.get("host_name") in manual_hosts:
            replaced[obj["id"]] = manual_hosts[obj["host_name"]]  # von Hand gesetzt: nicht verdoppeln
            continue
        before = known.get(key)
        if before is None:
            if obj.get("type") == "host":
                added.append(obj)
            elif obj.get("type") == "line":
                objects.append(obj)
            # neue Überschriften entfallen: neue Hosts stehen gesammelt unten
            continue
        for field in ("x", "y", "z"):
            if obj.get("type") != "line" and before.get(field) is not None:
                obj[field] = before[field]
        if obj.get("type") in ("host", "dyngroup", "textbox"):
            for field in ("display", "label_border", "textbox_width", "textbox_height",
                          "textbox_background", "textbox_border"):
                if before.get(field) is not None:
                    obj[field] = before[field]
            if before.get("label"):
                text = (obj.get("label") or {}).get("text")
                keep_new_text = key[0] in ("head", "dyn")  # enthält eine Anzahl
                obj["label"] = {**before["label"], **({"text": text} if keep_new_text else {})}
        else:  # Linie: von Hand gesetzten Knick behalten
            for field in ("mid_x", "mid_y", "line_width"):
                if before.get(field) is not None:
                    obj[field] = before[field]
        objects.append(obj)

    kept_y = [o["y"] for o in objects + manual if o.get("type") != "line" and isinstance(o.get("y"), (int, float))]
    if added:
        top = max(kept_y, default=0) + 90
        objects.append({
            "id": "gen_new", "type": "textbox", "x": 30, "y": top,
            "textbox_width": 420, "textbox_height": 26,
            "textbox_background": "#fff1c2", "textbox_border": "#d8b84a",
            "label": {"show": True, "size": 13, "color": "#000000", "background": "transparent",
                      "text": f"Neu hinzugekommen ({len(added)})"},
        })
        for index, obj in enumerate(added):
            obj["x"] = 90 + (index % NEW_PER_ROW) * NEW_CELL_W
            obj["y"] = top + 50 + (index // NEW_PER_ROW) * NEW_ROW_H
            objects.append(obj)

    # Verweise auf ersetzte oder früher anders benannte Objekte umbiegen
    final = {o["id"]: o for o in objects + manual}
    for obj_id, obj in old_by_id.items():
        key = _key(obj, old_by_id)
        if key and key[0] == "host" and obj_id not in final:
            match = next((o["id"] for o in final.values() if o.get("type") == "host" and o.get("host_name") == key[1]), None)
            if match:
                replaced[obj_id] = match
    for obj in objects + manual:
        if obj.get("type") != "line":
            continue
        for ref, x, y in (("start_ref", "x", "y"), ("end_ref", "x2", "y2")):
            target = replaced.get(obj.get(ref), obj.get(ref))
            if target and target in final:
                obj[ref] = target
                obj[x], obj[y] = final[target]["x"] + ICON_MID, final[target]["y"] + ICON_MID
            elif obj.get(ref):
                obj[ref] = None

    old_hosts = {k[1] for k in known if k[0] == "host"}
    new_hosts = {o.get("host_name") for o in new["objects"] if o.get("type") == "host"}
    result = {**old, "objects": objects + manual}
    xs = [o.get(f) for o in result["objects"] for f in ("x", "x2") if isinstance(o.get(f), (int, float))]
    ys = [o.get(f) for o in result["objects"] for f in ("y", "y2") if isinstance(o.get(f), (int, float))]
    result["canvas_width"] = int(max(old.get("canvas_width") or new["canvas_width"], max(xs, default=0) + 120))
    result["canvas_height"] = int(max(max(ys, default=0) + 80, 400))
    report = {
        "kept": sum(1 for k in known if k[0] == "host" and k[1] in new_hosts),
        "added": sorted(o["host_name"] for o in added),
        "removed": sorted(old_hosts - new_hosts),
        "manual": len(manual),
    }
    return result, report


def _api(base: str, path: str, data=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(
        base + path, data=None if data is None else json.dumps(data).encode(), headers=headers
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # OrbVis lauscht lokal
    with opener.open(request, timeout=120) as response:
        return json.load(response)


def _login(args) -> str:
    secret = os.environ.get("ORBVIS_PASSWORD")
    if not secret:
        path = pathlib.Path(os.environ["OMD_ROOT"]) / "var/check_mk/web" / args.user / "automation.secret"
        secret = path.read_text(encoding="utf-8").strip()
    return _api(args.url, "/auth/login", {"username": args.user, "password": secret})["access_token"]


def _backup(board: dict) -> pathlib.Path:
    directory = pathlib.Path(os.environ["OMD_ROOT"]) / "var/orbvis/board_backups"
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = directory / f"{board['name']}-{stamp}.json"
    path.write_text(json.dumps(board, indent=2), encoding="utf-8")
    return path


def publish(args, board: dict) -> int:
    """Board anlegen, ersetzen (``--overwrite``) oder fortschreiben (``--keep-positions``)."""
    board = _with_stable_ids(board)
    if args.dry_run and not args.keep_positions:
        return 0
    try:
        token = _login(args)
        try:
            old = _api(args.url, f"/boards/{args.name}", token=token)
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise
            old = None
        if old is not None and args.keep_positions:
            board, report = merge(old, board)
            for field, option in (("canvas_width", "min_width"), ("canvas_height", "min_height")):
                board[field] = max(board[field], getattr(args, option, 0))
            print(f"Positionen behalten: {report['kept']} Hosts, eigene Objekte: {report['manual']}")
            for label, key in (("Neu (unten abgelegt)", "added"), ("Entfallen", "removed")):
                names = report[key]
                print(f"{label}: {len(names)}" + (f"  {', '.join(names[:15])}{' ...' if len(names) > 15 else ''}" if names else ""))
        if args.dry_run:
            return 0
        if old is not None and not (args.overwrite or args.keep_positions):
            print(f"Board '{args.name}' existiert. --keep-positions (Anordnung behalten) oder --overwrite", file=sys.stderr)
            return 1
        if old is not None:
            print(f"Sicherung: {_backup(old)}")
        _api(args.url, "/boards/import" + ("?overwrite=true" if old is not None else ""), board, token)
    except urllib.error.HTTPError as exc:
        print(f"OrbVis-API: {exc.code} {exc.read().decode()[:600]}", file=sys.stderr)
        return 1
    print(f"Board '{args.name}' {'aktualisiert' if old is not None else 'angelegt'}")
    return 0
