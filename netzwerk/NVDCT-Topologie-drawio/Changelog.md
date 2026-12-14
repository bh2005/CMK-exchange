# Changelog – Topologie-Export (draw.io)

Checkmk-2.5-Erweiterung, neueste Version zuerst. Paketname: `topology_drawio`

## 1.0.0 – 2026-12-14 (Checkmk 2.5.0 oder neuer)

Erste öffentliche Version.

- GUI-Seite `topology_drawio.py` mit Menüeinträgen unter **Monitor > Overview** und **Setup > Hosts**.
- Export einer Hostgruppe (ganzer Standort) oder eines Hosts mit 1 bis 6 Ebenen als draw.io-Datei.
- Baum-Layout mit rechtwinkligen Linien: Kern oder Starthost oben, Endgeräte als Block unter ihrem Switch.
- Große Standorte werden auf mehrere draw.io-Seiten verteilt (Übersicht, Bereiche, Hosts ohne Verbindung).
  Seiten mit mehr als etwa 40 Kästen werden entlang der Verbindungen geteilt; Nachbarn aus anderen Bereichen
  erscheinen als ein Verweiskasten je Bereich.
- Seitennamen mit Klartext über die Kürzelliste `~/etc/check_mk/topology_drawio_abbrev.json`.
- Geräte nur mit MAC-Adresse oder Portname werden zu einem Sammelkasten zusammengefasst
  (Option, sie einzeln zu zeichnen).
