#!/usr/bin/env python3
"""parent_sync - Checkmk-Parents (SW, AP, FW) zyklisch aus LLDP/CDP-Daten (NVDCT) setzen.

Kette:  Router -> FW -> Core -> SW -> AP   (Router/obere Ebene per statischer Datei)

Vorgehen
  * Datenquelle: NVDCT-Staende ~/var/check_mk/topology/data/nvdct_*/data_L2_{LLDP,CDP}.json
  * Wurzeln:     je Standort-Insel (zusammenhaengender Teilgraph ohne APs/FW) die Core-Switches
                 (Name passt auf core_regex, Standard "core"); ohne Core der Switch mit den meisten Nachbarn.
  * Switches:    Breitensuche von den Wurzeln; Parent = Nachbar in Richtung Core.
                 Bleibt der bisherige (vom Script gesetzte) Parent gueltig, wird er behalten.
  * Core:        hat ein Core eine Firewall als Nachbar, ist die FW der Parent des Cores.
  * AP:          Parent = Switch-Nachbar im juengsten der letzten APS_STAENDE Staende
                 (Offline-APs fehlen im aktuellen Stand).
  * Statische Parents: ~/etc/parent_sync/static.json  {"host": ["parent", ...]}
                 (z. B. Router/FW pro Standort; hat Vorrang, wird als "verwaltet" markiert)

Sicherheit
  * Es aendert nur Hosts OHNE Parent oder mit einem Parent, den es selbst gesetzt hat
    (Zustand ~/var/parent_sync/managed.json). Von Hand gesetzte Parents bleiben.
  * Plausibilitaetsgrenzen: Stand nicht aelter als MAX_ALTER_TAGE, mind. MIN_KNOTEN Knoten,
    mehr als MAX_AENDERUNGEN Aenderungen nur mit --force.
  * Standard ist ein Trockenlauf; Schreiben nur mit --apply, Aktivieren nur mit --activate (fremde ausstehende Aenderungen nur mit --activate-foreign).
"""
import argparse, collections, datetime, glob, json, os, re, subprocess, sys, time
import urllib.error, urllib.request

SITE = os.environ.get("OMD_SITE") or sys.exit("Bitte als Site-Benutzer ausfuehren (OMD_SITE fehlt)")
ROOT = os.environ.get("OMD_ROOT", "/omd/sites/" + SITE)
TOPO = ROOT + "/var/check_mk/topology/data/"
STATE_DIR = ROOT + "/var/parent_sync/"
CONF_DIR = ROOT + "/etc/parent_sync/"
CONF = CONF_DIR + "config.json"
STATIC = CONF_DIR + "static.json"

# Vorgaben - alles in ~/etc/parent_sync/config.json ueberschreibbar
DEFAULTS = {
    "api_user": "parent_sync",          # Automation-Benutzer
    "secret_file": CONF_DIR + "secret", # Datei mit dem Automation-Secret
    "api_url": "",                      # leer = aus APACHE_TCP_PORT der Site ableiten
    "core_regex": "core",               # Wurzeln: Switches, deren Name dazu passt
    "fw_regex": r"(^|[-_])(fg\d*|fgt\d*|fw[s]?\d*)([-_]|$)",   # Firewalls
    "ap_regex": r"^(apx|ap)-",          # Access Points
    "sw_staende": 3,                    # Staende fuer Switch-Nachbarschaft (Vereinigung)
    "ap_staende": 14,                   # Staende fuer AP-Zuordnung (juengster Treffer gewinnt)
    "max_alter_tage": 2,                # aelteren NVDCT-Stand nicht verwenden
    "min_knoten": 20,                   # Plausibilitaet: mindestens so viele Knoten im Graph
    "max_aenderungen": 400,             # mehr Aenderungen je Lauf nur mit --force
}
CFG = dict(DEFAULTS)
if os.path.exists(CONF):
    CFG.update({k: v for k, v in json.load(open(CONF)).items() if not k.startswith("_")})
API_USER = CFG["api_user"]
SECRET = CFG["secret_file"]
SW_STAENDE = int(CFG["sw_staende"])
APS_STAENDE = int(CFG["ap_staende"])
MAX_ALTER_TAGE = float(CFG["max_alter_tage"])
MIN_KNOTEN = int(CFG["min_knoten"])
MAX_AENDERUNGEN = int(CFG["max_aenderungen"])
FW_RX = re.compile(CFG["fw_regex"])
AP_RX = re.compile(CFG["ap_regex"])
CORE_RX = re.compile(CFG["core_regex"])


def api_url():
    if CFG["api_url"]:
        return CFG["api_url"].rstrip("/")
    try:
        port = subprocess.run(["omd", "config", "show", "APACHE_TCP_PORT"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        port = "5000"
    return "http://127.0.0.1:%s/%s/check_mk/api/1.0" % (port, SITE)


def log(msg):
    line = "%s %s" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line)


def livestatus_hosts():
    q = "GET hosts\nColumns: name parents\nOutputFormat: json\n"
    out = subprocess.run(["unixcat", ROOT + "/tmp/run/live"], input=q.encode(),
                         capture_output=True, check=True).stdout
    return {h[0]: list(h[1]) for h in json.loads(out)}


def load_stands():
    """NVDCT-Staende (Ordner mit data_L2_LLDP.json/CDP.json), neuester zuerst."""
    st = [d for d in glob.glob(TOPO + "*") if os.path.isdir(d) and
          (os.path.exists(d + "/data_L2_LLDP.json") or os.path.exists(d + "/data_L2_CDP.json"))]
    if not st:
        raise SystemExit("keine NVDCT-Staende unter %s gefunden" % TOPO)
    return sorted(st, key=os.path.getmtime, reverse=True)


def read_edges(stand_dir):
    edges = set()
    for fn in ("data_L2_LLDP.json", "data_L2_CDP.json"):
        p = os.path.join(stand_dir, fn)
        if not os.path.exists(p):
            continue
        d = json.load(open(p))
        for (a, b), _ in d["connections"]:
            if "@" in a and "@" in b:
                da = a.split("@", 1)[1].lower()
                db = b.split("@", 1)[1].lower()
                if da != db:
                    edges.add((da, db))
    return edges


def is_ap(n):
    return bool(AP_RX.search(n))


def is_fw(n):
    return bool(FW_RX.search(n))


def compute(hosts, stands, old_managed):
    """liefert {host_lower: parent_lower}"""
    low = {n.lower(): n for n in hosts}
    # Kanten
    sw_edges = set()
    for sd in stands[:SW_STAENDE]:
        sw_edges |= read_edges(sd)
    adj = collections.defaultdict(set)
    for a, b in sw_edges:
        if a in low and b in low:
            adj[a].add(b)
            adj[b].add(a)
    knoten = len(adj)

    sw_nodes = {n for n in adj if not is_ap(n) and not is_fw(n)}
    fw_nodes = {n for n in adj if is_fw(n)}
    # Inseln der Switches
    seen, inseln = set(), []
    for n in sorted(sw_nodes):
        if n in seen:
            continue
        comp, q = {n}, collections.deque([n])
        while q:
            x = q.popleft()
            for m in adj[x]:
                if m in sw_nodes and m not in comp:
                    comp.add(m)
                    q.append(m)
        seen |= comp
        inseln.append(comp)
    result, roots = {}, set()
    for comp in inseln:
        r = {n for n in comp if CORE_RX.search(n)}
        if not r:
            r = {max(comp, key=lambda x: (len(adj[x]), x))}
        roots |= r
    # BFS (mehrere Quellen); Tiefe zuerst, dann Parent waehlen
    dist = {r: 0 for r in roots}
    q = collections.deque(sorted(roots))
    while q:
        n = q.popleft()
        for m in sorted(adj[n]):
            if m in sw_nodes and m not in dist:
                dist[m] = dist[n] + 1
                q.append(m)
    for n, dn in dist.items():
        if dn == 0:
            continue
        cands = sorted(m for m in adj[n] if m in dist and dist[m] == dn - 1)
        if not cands:
            continue
        cur = old_managed.get(n)
        result[n] = cur if cur in cands else cands[0]
    # Core -> Firewall
    for r in roots:
        fws = sorted(f for f in adj[r] if f in fw_nodes)
        if fws:
            result[r] = fws[0]
    # APs: juengster Stand mit Switch-Nachbar; bei mehreren Nachbarn im selben Stand bleibt
    # der bisherige (vom Script gesetzte) Parent, sonst der kleinste Name (deterministisch)
    ap_par, ap_done = {}, set()
    for sd in stands[:APS_STAENDE]:
        cands = collections.defaultdict(set)
        for a, b in read_edges(sd):
            for x, y in ((a, b), (b, a)):
                if is_ap(x) and not is_ap(y) and x in low and y in low and x not in ap_done:
                    cands[x].add(y)
        for x, cs in cands.items():
            cs = sorted(cs)
            cur = old_managed.get(x)
            ap_par[x] = cur if cur in cs else cs[0]
            ap_done.add(x)
    result.update(ap_par)
    return result, roots, knoten, len(inseln)


class Api:
    def __init__(self):
        self.h = {"Authorization": "Bearer %s %s" % (API_USER, open(SECRET).read().strip()),
                  "Accept": "application/json", "Content-Type": "application/json"}

    def call(self, path, body=None, method="GET", extra=None):
        h = dict(self.h)
        h.update(extra or {})
        req = urllib.request.Request(api_url() + path, data=json.dumps(body).encode() if body is not None else None,
                                     headers=h, method=method)
        return urllib.request.urlopen(req, timeout=120)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="Parents schreiben (sonst Trockenlauf)")
    ap.add_argument("--activate", action="store_true", help="nach dem Schreiben aktivieren")
    ap.add_argument("--activate-foreign", action="store_true",
                    help="beim Aktivieren auch fremde, noch nicht aktivierte Aenderungen mit aktivieren")
    ap.add_argument("--force", action="store_true", help="Plausibilitaetsgrenzen ignorieren")
    ap.add_argument("--report", help="Aenderungen als JSON-Datei ausgeben")
    a = ap.parse_args()

    os.makedirs(STATE_DIR, exist_ok=True)
    mpath = STATE_DIR + "managed.json"
    managed = json.load(open(mpath)) if os.path.exists(mpath) else {}   # host(orig) -> parent(orig)
    managed_low = {k.lower(): v.lower() for k, v in managed.items()}

    stands = load_stands()
    alter = (time.time() - os.path.getmtime(stands[0])) / 86400
    if alter > MAX_ALTER_TAGE and not a.force:
        raise SystemExit("neuester NVDCT-Stand ist %.1f Tage alt - Abbruch" % alter)

    hosts = livestatus_hosts()
    low = {n.lower(): n for n in hosts}
    wanted, roots, knoten, inseln = compute(hosts, stands, managed_low)
    if knoten < MIN_KNOTEN and not a.force:
        raise SystemExit("nur %d Knoten im Graph (min. %d) - Abbruch" % (knoten, MIN_KNOTEN))

    static = json.load(open(STATIC)) if os.path.exists(STATIC) else {}
    static = {k: v for k, v in static.items() if not k.startswith("_")}

    changes, skipped_manual, same = [], 0, 0
    todo = {}
    for h_low, p_low in wanted.items():
        todo[low[h_low]] = [low[p_low]]
    for h, p in static.items():
        if h in hosts:
            todo[h] = [x for x in p if x in hosts]

    for h, par in todo.items():
        cur = hosts[h]
        if cur == par:
            same += 1
            managed[h] = par[0] if par else ""
            continue
        mine = (not cur) or (h in managed and [managed[h]] == cur)
        if not mine:
            skipped_manual += 1
            continue
        changes.append((h, cur, par))

    log("Staende: %s | Knoten %d | Inseln %d | Wurzeln %d | Ziel-Parents %d" %
        (os.path.basename(stands[0]), knoten, inseln, len(roots), len(todo)))
    log("unveraendert %d | von Hand gesetzt (uebersprungen) %d | zu aendern %d" %
        (same, skipped_manual, len(changes)))
    if a.report:
        json.dump([{"host": h, "alt": c, "neu": p} for h, c, p in changes], open(a.report, "w"),
                  indent=1, ensure_ascii=False)
    if not a.apply:
        for h, c, p in changes[:15]:
            log("  [Trockenlauf] %s: %s -> %s" % (h, c, p))
        log("Trockenlauf - nichts geschrieben (--apply zum Schreiben)")
        return
    if len(changes) > MAX_AENDERUNGEN and not a.force:
        raise SystemExit("%d Aenderungen > Grenze %d - mit --force bestaetigen" % (len(changes), MAX_AENDERUNGEN))
    if not changes:
        json.dump(managed, open(mpath + ".tmp", "w"))
        os.replace(mpath + ".tmp", mpath)
        log("keine Aenderungen")
        return

    api = Api()
    ok = 0
    for i in range(0, len(changes), 40):
        chunk = changes[i:i + 40]
        body = {"entries": [{"host_name": h, "update_attributes": {"parents": p}} for h, _, p in chunk]}
        try:
            api.call("/domain-types/host_config/actions/bulk-update/invoke", body, "PUT")
            for h, _, p in chunk:
                managed[h] = p[0] if p else ""
            ok += len(chunk)
        except urllib.error.HTTPError as e:
            log("FEHLER Bulk-Update ab %d: %s %s" % (i, e.code, e.read()[:300]))
    json.dump(managed, open(mpath + ".tmp", "w"))
    os.replace(mpath + ".tmp", mpath)
    log("Parents geschrieben: %d von %d" % (ok, len(changes)))

    if ok and a.activate:
        try:
            api.call("/domain-types/activation_run/actions/activate-changes/invoke",
                     {"redirect": False, "sites": [SITE], "force_foreign_changes": bool(a.activate_foreign)}, "POST",
                     {"If-Match": "*"})
            log("Aktivierung angestossen")
        except urllib.error.HTTPError as e:
            log("WARNUNG Aktivierung nicht erfolgt (%s): %s - bitte manuell aktivieren" % (e.code, e.read()[:300]))


if __name__ == "__main__":
    main()
