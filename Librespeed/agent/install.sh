#!/bin/bash
# Installiert das LibreSpeed-Agentenplugin auf einem Linux-Server mit Checkmk-Agent (als root).
# Aufruf im Ordner agent/:  bash install.sh
# Deinstallation:  rm /usr/lib/check_mk_agent/plugins/300/librespeed_speedtest
set -euo pipefail
cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo "bitte als root ausfuehren" >&2; exit 1; }
command -v python3 >/dev/null || { echo "python3 fehlt" >&2; exit 1; }

install -d -m 755 /usr/lib/check_mk_agent/plugins/300 /var/lib/check_mk_agent /etc/check_mk
install -m 755 librespeed_speedtest.py /usr/lib/check_mk_agent/plugins/300/librespeed_speedtest
if [ ! -e /etc/check_mk/librespeed_speedtest.cfg ]; then
    install -m 644 librespeed_speedtest.cfg.example /etc/check_mk/librespeed_speedtest.cfg
    echo "Konfiguration angelegt: /etc/check_mk/librespeed_speedtest.cfg - Eintrag 'server' anpassen!"
fi

echo "Testlauf (ca. 15 s, ohne gesetzten Server kommt eine Fehlermeldung) ..."
python3 /usr/lib/check_mk_agent/plugins/300/librespeed_speedtest --no-delay
echo "Fertig. Der Agent fuehrt den Check alle 5 Minuten aus; in Checkmk Service-Discovery fuer den Host ausfuehren."
