#!/usr/bin/env python3
"""Checkmk-Agentenplugin: reale Geschwindigkeit eines Standorts zu einem LibreSpeed-Server.

Misst gegen einen LibreSpeed-Server, standardmaessig per HTTP ohne Proxy (eigener Server), optional per
HTTPS (https = yes) und ueber einen HTTP-Proxy (proxy = host:port), z. B. fuer oeffentliche Server:
    Download  GET  /backend/garbage.php?ckSize=<MB>   (Zufallsdaten, Bytes werden beim Empfang gezaehlt)
    Upload    POST /backend/empty.php                 (Body = Zufallsbytes, kleiner Sendepuffer)
    Latenz    GET  /backend/empty.php                 (Keep-Alive, Median), Jitter, Verlust

Ausgabe: Agentensektion <<<librespeed_speedtest:sep(0)>>> mit einer JSON-Zeile. Bewertung, Schwellen und
Graphen macht das Checkmk-Addon (cmk_addon/, Regel "LibreSpeed Speedtest" in der GUI).
Nur Standardbibliothek, Python >= 3.6, nur Linux (fcntl).

Installation: siehe install.sh (Agent-Verzeichnis plugins/300, also alle 5 Minuten,
gecacht). Einstellungen in /etc/check_mk/librespeed_speedtest.cfg (siehe librespeed_speedtest.cfg.example).

Last: Zeitbudget je Richtung (duration_s, Standard 5 s) UND Byte-Obergrenze je Richtung
(max_mb_per_direction, Standard 40 MB). Bei langsamen Leitungen wirkt die Zeit, bei schnellen die Obergrenze.
Der Einschwingvorgang (TCP-Slow-Start) wird ausgeklammert: gemessen wird erst nach grace_s Sekunden.

Hinweis: Das Zaehlen beim Upload erfolgt beim Senden in den Kernel-Puffer. Der Sendepuffer wird klein
gesetzt (64 KB), damit das Ergebnis die Leitung und nicht den Puffer misst.
"""
import argparse
import configparser
import fcntl
import http.client
import json
import os
import random
import socket
import ssl
import statistics
import sys
import threading
import time

DEFAULTS = {
    "server": "",
    "port": "",
    "https": "no",
    "proxy": "",
    "path": "/backend",
    "streams": "3",
    "duration_s": "5",
    "grace_s": "1",
    "max_mb_per_direction": "40",
    "ping_count": "10",
    "timeout_s": "5",
    "start_delay_max_s": "20",
}
CONFIG_PATH = "/etc/check_mk/librespeed_speedtest.cfg"
LOCK_PATH = "/var/lib/check_mk_agent/librespeed_speedtest.lock"


def load_config(path):
    cp = configparser.ConfigParser(defaults=DEFAULTS, interpolation=None, inline_comment_prefixes=("#",))
    cp.read(path)
    sec = cp["speedtest"] if cp.has_section("speedtest") else cp["DEFAULT"]
    return sec


def parse_proxy(value):
    """'host:port' oder 'http://host:port/' -> (host, port); leer -> None. Ohne Anmeldung."""
    value = value.strip()
    if not value:
        return None
    host, _, port = value.split("://")[-1].rstrip("/").rpartition(":")
    if not host or not port.isdigit():
        raise ValueError("proxy muss host:port sein, nicht %r" % value)
    return host, int(port)


def fnum(sec, key):
    val = sec.get(key, "").strip()
    return float(val.replace(",", ".")) if val else None


def set_stop(state):
    """Unter Lock aufrufen: Stopp markieren und Zeit/Bytes des ersten Stopps festhalten."""
    state["stop"] = True
    if state["t_stop"] is None:
        state["t_stop"] = time.perf_counter()
        state["b_stop"] = state["bytes"]


class Measure:
    def __init__(self, cfg):
        self.host = cfg.get("server")
        self.https = cfg.get("https").strip().lower() in ("yes", "true", "on", "1")
        self.port = int(cfg.get("port").strip() or (443 if self.https else 80))
        self.proxy = parse_proxy(cfg.get("proxy"))
        self.path = cfg.get("path").rstrip("/")
        # Ein HTTP-Proxy erwartet ohne TLS die vollstaendige URL in der Anfragezeile
        if self.proxy and not self.https:
            self.path = "http://%s:%d%s" % (self.host, self.port, self.path)
        self.timeout = float(cfg.get("timeout_s"))
        self.streams = max(1, int(cfg.get("streams")))
        self.duration = float(cfg.get("duration_s"))
        self.grace = min(float(cfg.get("grace_s")), self.duration / 2)
        self.cap_bytes = int(float(cfg.get("max_mb_per_direction")) * 1024 * 1024)
        self.ping_count = max(3, int(cfg.get("ping_count")))

    def conn(self):
        host, port = self.proxy or (self.host, self.port)
        if not self.https:
            return http.client.HTTPConnection(host, port, timeout=self.timeout)
        c = http.client.HTTPSConnection(host, port, timeout=self.timeout, context=ssl.create_default_context())
        if self.proxy:
            c.set_tunnel(self.host, self.port)              # CONNECT, TLS endet erst beim Zielserver
        return c

    # ---- Latenz / Jitter / Verlust ----------------------------------------------------------
    def ping(self):
        rtts, lost = [], 0
        c = self.conn()
        try:
            for i in range(self.ping_count + 1):          # 1. Anfrage = Verbindungsaufbau, wird verworfen
                t0 = time.perf_counter()
                try:
                    c.request("GET", "%s/empty.php?r=%d" % (self.path, random.getrandbits(32)))
                    r = c.getresponse()
                    r.read()
                    dt = (time.perf_counter() - t0) * 1000.0
                    if r.status != 200:
                        raise OSError("HTTP %d" % r.status)
                    if i:
                        rtts.append(dt)
                except (OSError, http.client.HTTPException):
                    if i:
                        lost += 1
                    c.close()
                    c = self.conn()
                time.sleep(0.05)
        finally:
            c.close()
        if not rtts:
            return None
        jitter = statistics.mean(abs(a - b) for a, b in zip(rtts, rtts[1:])) if len(rtts) > 1 else 0.0
        return {"latency_ms": statistics.median(rtts), "jitter_ms": jitter,
                "loss_pct": 100.0 * lost / self.ping_count}

    # ---- Durchsatz --------------------------------------------------------------------------
    def _run(self, worker):
        """Startet Worker-Threads, misst nach der Grace-Zeit. Liefert Mbit/s oder None.

        Erreicht ein Worker die Byte-Obergrenze schon vor Ablauf der Grace-Zeit (sehr schnelle
        Leitung), gilt das ganze Fenster von Start bis Stopp."""
        state = {"bytes": 0, "stop": False, "errors": 0, "t_stop": None, "b_stop": 0}
        lock = threading.Lock()
        threads = [threading.Thread(target=worker, args=(state, lock), daemon=True)
                   for _ in range(self.streams)]
        t_start = time.perf_counter()
        for t in threads:
            t.start()
        time.sleep(self.grace)
        with lock:
            if state["stop"]:
                b1, t1 = 0, t_start
            else:
                b1, t1 = state["bytes"], time.perf_counter()
        while time.perf_counter() - t_start < self.duration:
            with lock:
                if state["stop"]:
                    break
            time.sleep(0.02)
        with lock:
            set_stop(state)
            b2, t2 = state["b_stop"], state["t_stop"]
        for t in threads:
            t.join(timeout=self.timeout + 1)
        if t2 - t1 < 0.02 or b2 <= b1:
            return None
        return (b2 - b1) * 8.0 / (t2 - t1) / 1e6

    def download(self):
        def worker(state, lock):
            c = self.conn()
            try:
                while True:
                    with lock:
                        if state["stop"]:
                            return
                    try:
                        c.request("GET", "%s/garbage.php?ckSize=4&r=%d" % (self.path, random.getrandbits(32)))
                        r = c.getresponse()
                        if r.status != 200:
                            raise OSError("HTTP %d" % r.status)
                        while True:
                            data = r.read(65536)
                            if not data:
                                break
                            with lock:
                                state["bytes"] += len(data)
                                if state["bytes"] >= self.cap_bytes:
                                    set_stop(state)
                                if state["stop"]:
                                    return
                    except (OSError, http.client.HTTPException):
                        with lock:
                            state["errors"] += 1
                            if state["errors"] > 5:
                                set_stop(state)
                        c.close()
                        c = self.conn()
            finally:
                c.close()
        return self._run(worker)

    def upload(self):
        body = os.urandom(1024 * 1024)
        block = 65536

        def worker(state, lock):
            c = self.conn()
            try:
                while True:
                    with lock:
                        if state["stop"]:
                            return
                    try:
                        c.connect()
                        c.sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 65536)
                        c.putrequest("POST", "%s/empty.php?r=%d" % (self.path, random.getrandbits(32)))
                        c.putheader("Content-Type", "application/octet-stream")
                        c.putheader("Content-Length", str(len(body)))
                        c.endheaders()
                        for off in range(0, len(body), block):
                            c.sock.sendall(body[off:off + block])
                            with lock:
                                state["bytes"] += min(block, len(body) - off)
                                if state["bytes"] >= self.cap_bytes:
                                    set_stop(state)
                                if state["stop"]:
                                    return
                        r = c.getresponse()
                        r.read()
                        c.close()
                    except (OSError, http.client.HTTPException):
                        with lock:
                            state["errors"] += 1
                            if state["errors"] > 5:
                                set_stop(state)
                        c.close()
                        c = self.conn()
            finally:
                c.close()
        return self._run(worker)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split(chr(10))[0])
    ap.add_argument("--config", default=CONFIG_PATH)
    ap.add_argument("--no-delay", action="store_true", help="Startverzoegerung ueberspringen (Test)")
    args = ap.parse_args()
    cfg = load_config(args.config)

    # Nie zwei Laeufe gleichzeitig (verfaelscht sonst die Messung)
    try:
        os.makedirs(os.path.dirname(LOCK_PATH), exist_ok=True)
        lockf = open(LOCK_PATH, "w")
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return 0
    except OSError:
        lockf = None

    if not args.no_delay:
        time.sleep(random.uniform(0, float(cfg.get("start_delay_max_s"))))

    m = Measure(cfg)
    if not m.host:
        print("<<<librespeed_speedtest:sep(0)>>>")
        print(json.dumps({"ts": int(time.time()), "error": "no_server"}))
        return 0
    out = {"ts": int(time.time()), "server": "%s:%s" % (m.host, m.port), "streams": m.streams}
    if m.proxy:
        out["proxy"] = "%s:%d" % m.proxy
    # Takt = Name des Agent-Unterordners (plugins/3600), damit der Check das erlaubte Alter kennt
    folder = os.path.basename(os.path.dirname(os.path.abspath(__file__)))
    if folder.isdigit():
        out["interval_s"] = int(folder)
    p = m.ping()
    if p is None:
        out["error"] = "unreachable"
        out["pings"] = m.ping_count
    else:
        out.update({k: round(v, 3) for k, v in p.items()})
        for key, fn in (("down_mbit", m.download), ("up_mbit", m.upload)):
            v = fn()
            out[key] = None if v is None else round(v, 3)
    print("<<<librespeed_speedtest:sep(0)>>>")
    print(json.dumps(out, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
