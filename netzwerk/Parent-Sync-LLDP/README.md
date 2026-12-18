# Parent-Sync: Checkmk-Parents aus LLDP/CDP setzen

Ein Skript für den Site-Benutzer, das die **Parents** (Eltern-Hosts) von Switches, Firewalls und Access Points
**aus den LLDP/CDP-Daten des NVDCT** ableitet und in Checkmk setzt. Es läuft per Cron und zieht die Parents bei jeder
Änderung der Verkabelung nach. Fällt ein Uplink-Switch aus, melden die dahinter liegenden Geräte **UNREACHABLE**
statt DOWN, und es gibt keinen Alarmsturm.

**Repository:** [bh2005/CMK-exchange](https://github.com/bh2005/CMK-exchange/tree/main/netzwerk/Parent-Sync-LLDP)

## Was es tut

Die Kette ist **Router, Firewall, Core, Switch, Access Point**.

* **Wurzeln:** Das Skript bildet aus den LLDP/CDP-Verbindungen Inseln (je Standort ein zusammenhängender Teil des
  Netzes). In jeder Insel sind die **Core-Switches** die Wurzeln (Name passt auf `core_regex`). Gibt es keinen,
  nimmt es den Switch mit den meisten Nachbarn.
* **Switches:** Breitensuche von den Wurzeln aus. Der Parent ist der Nachbar in Richtung Core. Bleibt der bisherige
  Parent gültig, behält das Skript ihn (kein Hin und Her bei gleich langen Wegen).
* **Firewall:** Hängt eine Firewall (Name passt auf `fw_regex`) direkt am Core, wird sie der Parent des Cores.
* **Access Points:** Parent ist der Switch aus dem jüngsten NVDCT-Stand, in dem der AP auftaucht. Ausgeschaltete APs
  fehlen im aktuellen Stand und werden deshalb aus den älteren Ständen ergänzt (Standard: 14).
* **Obere Ebene (Router, Firewall zum Standort):** LLDP endet am Standortrand. Diese Verbindungen lassen sich in
  einer kleinen Datei `static.json` vorgeben (siehe unten).

Das Skript ändert **nur** Hosts ohne Parent oder mit einem Parent, den es selbst gesetzt hat (Merkliste
`~/var/parent_sync/managed.json`). **Von Hand gesetzte Parents bleiben unberührt.**

## Voraussetzungen

* Checkmk **2.5** (getestet mit 2.5.0p18; die REST-API-Aufrufe gibt es auch in 2.3/2.4, dort ungetestet).
* MKP **NVDCT** mit regelmäßigem Lauf, der LLDP (und optional CDP) einsammelt, z. B. per Cron:
  `nvdct -l LLDP CDP -d` legt die Staende unter `~/var/check_mk/topology/data/<ordner>/` ab.
* Hostnamen in Checkmk sind identisch mit den Systemnamen (sysName) der Geräte (Groß/Kleinschreibung egal).
  Abweichende Namen verknüpft die NVDCT-Konfiguration über `L2_NEIGHBOR_TO_HOST_MAP`.
* Ein Automation-Benutzer mit eingeschränkter Rolle (siehe HowTo).

## HowTo: Einrichtung

### 1. Installation

Per MKP: `mkp/parent_sync-1.0.0.mkp` unter **Setup > Maintenance > Extension packages** hochladen und aktivieren,
oder als Site-Benutzer:

```bash
mkp add parent_sync-1.0.0.mkp
mkp enable parent_sync 1.0.0
```

Manuell: `cmk25/local/bin/parent_sync.py` nach `~/local/bin/` kopieren und mit `chmod 750` ausführbar machen.

### 2. Rolle und Automation-Benutzer anlegen

Das Skript soll nur Hosts bearbeiten und aktivieren dürfen, keine Administratorrechte haben.

1. **Setup > Users > Roles:** Rolle `parent_sync` aus der Rolle `guest` klonen. Folgende Rechte einschalten:
   `General > Use the GUI`, `Setup > Use Setup`, `Setup > Edit hosts`, `Setup > Modify existing hosts`,
   `Setup > Read access to all hosts and folders`, `Setup > Write access to all hosts and folders`,
   `Setup > Activate changes`.
2. **Setup > Users > Users > Add user:** Benutzer `parent_sync`, Authentifizierung **Automation secret**, Rolle
   `parent_sync`. **Wichtig:** den Benutzer nicht sperren (kein „Disable login“), sonst lehnt die REST-API ihn ab
   (`401 Wrong credentials`).
3. Das Secret in die Datei legen (nur für den Site-Benutzer lesbar):

```bash
mkdir -p ~/etc/parent_sync && chmod 700 ~/etc/parent_sync
umask 077; echo 'DAS-SECRET' > ~/etc/parent_sync/secret
```

### 3. Konfiguration (optional)

`~/etc/parent_sync/config.json`, alle Einträge sind optional. Vorlage: `config.json.example`.

| Schlüssel | Bedeutung | Standard |
|---|---|---|
| `api_user` | Name des Automation-Benutzers | `parent_sync` |
| `secret_file` | Datei mit dem Secret | `~/etc/parent_sync/secret` |
| `api_url` | REST-API-Basis-URL; leer = aus `APACHE_TCP_PORT` der Site | leer |
| `core_regex` | Namensmuster der Wurzeln (Core-Switches) | `core` |
| `fw_regex` | Namensmuster der Firewalls | `(^\|[-_])(fg\d*\|fgt\d*\|fw[s]?\d*)([-_]\|$)` |
| `ap_regex` | Namensmuster der Access Points | `^(apx\|ap)-` |
| `sw_staende` | NVDCT-Staende für die Switch-Nachbarschaft | 3 |
| `ap_staende` | NVDCT-Staende für die AP-Zuordnung | 14 |
| `max_alter_tage` | älterer NVDCT-Stand wird nicht verwendet | 2 |
| `min_knoten` | Plausibilität: mindestens so viele Knoten im Graph | 20 |
| `max_aenderungen` | mehr Änderungen je Lauf nur mit `--force` | 400 |

### 4. Trockenlauf

```bash
~/local/bin/parent_sync.py --report /tmp/parent_sync_report.json
```

Zeigt Kennzahlen (Knoten, Inseln, Wurzeln), die Zahl der Änderungen und die ersten Beispiele. Geschrieben wird nichts.
Die Datei aus `--report` listet alle Änderungen (`host`, `alt`, `neu`). Vor dem ersten echten Lauf prüfen, ob die
Wurzeln stimmen: Hosts mit vielen Kindern sollten die Core-Switches sein.

### 5. Erster echter Lauf

```bash
~/local/bin/parent_sync.py --apply --activate --force
```

* `--apply` schreibt die Parents per REST-API (in Paketen zu 40 Hosts).
* `--activate` aktiviert danach die Änderungen der Site. Liegen **fremde, noch nicht aktivierte Änderungen** anderer
  Benutzer vor, verweigert Checkmk das (`403`). Das Skript meldet eine Warnung, dann bitte manuell aktivieren.
  Mit `--activate-foreign` aktiviert es diese fremden Änderungen mit. Das nur nutzen, wenn niemand halbfertige
  Änderungen in der Site liegen lässt.
* `--force` hebt die Plausibilitätsgrenzen auf. Beim ersten Lauf nötig, weil viele Änderungen anfallen.

### 6. Zyklischer Lauf

Cron kurz nach dem NVDCT-Lauf, `~/etc/cron.d/parent_sync` (Beispiel: `cron.example`):

```
50 6 * * * ~/local/bin/parent_sync.py --apply --activate >> ~/var/log/parent_sync.log 2>&1
```

Ohne `--force`: Ein Lauf mit mehr als `max_aenderungen` Änderungen, ein zu alter Stand oder ein zu kleiner Graph
bricht ab und schreibt nichts. Das schützt vor kaputten Eingangsdaten.

## Obere Ebene: `static.json`

Router und die Firewall zum Standort sind per LLDP nicht verbunden. Diese Zuordnung steht in
`~/etc/parent_sync/static.json` (Vorlage: `static.json.example`), sie hat Vorrang vor der Berechnung:

```json
{
  "_hinweis": "Host -> Liste der Parents; Schlüssel mit _ am Anfang sind Kommentare",
  "sw-ber-core-01": ["fw-ber-01"],
  "sw-ber-core-02": ["fw-ber-01"],
  "fw-ber-01": ["rt-ber-wan-01"]
}
```

Auch diese Einträge setzt das Skript nur bei Hosts ohne Parent oder mit einem von ihm gesetzten Parent.

## Parameter

| Parameter | Wirkung |
|---|---|
| (keiner) | Trockenlauf, nichts wird geschrieben |
| `--apply` | Parents schreiben |
| `--activate` | nach dem Schreiben aktivieren (nur bei Änderungen) |
| `--activate-foreign` | beim Aktivieren auch fremde, noch nicht aktivierte Änderungen anderer Benutzer aktivieren |
| `--force` | Plausibilitätsgrenzen ignorieren |
| `--report DATEI` | Änderungen als JSON ausgeben |

## Rückgängig machen

* Die Parents, die das Skript gesetzt hat, stehen in `~/var/parent_sync/managed.json` (Host, Parent). Zum Entfernen
  für diese Hosts die Parents in Checkmk löschen (z. B. per REST-API mit `update_attributes` und `parents: []`).
* Cron-Eintrag entfernen und das Paket deaktivieren (`mkp disable parent_sync`).
* `--report` vor einem echten Lauf legt den alten Zustand (`alt`) jedes geänderten Hosts ab.

## Hinweise und Grenzen

* Die Qualität der Parents hängt an den LLDP-Daten. Geräte ohne Nachbar im Graph bekommen keinen Parent.
* Hosts, die per DCD angelegt wurden, behalten ihre gesperrten Attribute; `parents` gehört nicht dazu und lässt sich
  setzen. Prüfe das in deiner Installation.
* Wird ein Gerät umgehängt, zieht der Parent beim nächsten Lauf nach, aber erst, wenn der neue Nachbar im LLDP-Stand
  auftaucht (AP: bis 14 Stände).
* Redundante Pfade (zwei Cores, mehrere Uplinks): Das Skript wählt einen deterministisch (kleinster Name) und
  behält ihn, solange er gültig ist. Checkmk-Parents kennen mehrere Parents pro Host; die Wahl eines davon ist eine
  Vereinfachung.
* Das Skript legt nichts an: Hosts, die nicht in Checkmk existieren, werden übersprungen.

---

**Lizenz:** GPLv2 · **Autor:** Bernd Holzhauer
