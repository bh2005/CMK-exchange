# SMSEagle API v2

Benachrichtigungen aus Checkmk über ein [SMSEagle](https://www.smseagle.eu/)-Hardware-SMS-Gateway (API v2):
als **SMS**, als **Sprachanruf mit Text-to-Speech** oder als **Anruf mit WAV-Datei**.
Ein zweites SMSEagle kann als Ausweichgerät eingetragen werden.

![Checkmk](https://img.shields.io/badge/Checkmk-2.5-green) ![Typ](https://img.shields.io/badge/Typ-Notification%20(MKP)-blue)

## Was es kann

- SMS, TTS-Anruf (Stimme wählbar) oder WAV-Anruf (Datei vom Gerät)
- Empfänger aus der Pager-Adresse des Kontakts: Telefonnummern, Kontakte und Gruppen aus dem SMSEagle-Telefonbuch, auch gemischt
- Ausweichgerät: Ist das erste SMSEagle nicht erreichbar oder lehnt es ab, geht die Nachricht über das zweite raus
- Eigene Textvorlage mit Checkmk-Makros wie `$HOSTNAME$` oder `$SERVICEOUTPUT$`
- Wiederholung bei vorübergehenden Fehlern: Checkmk versucht es später erneut, statt die Nachricht zu verwerfen
- Passwortspeicher von Checkmk für die Access-Tokens nutzbar
- **Gateway-Profile auf dem Server:** URL, Token, Ausweichgerät, Modem und Zertifikatsprüfung stehen in einer Datei auf dem
  Checkmk-Server. Wer eine eigene Benachrichtigung anlegt, muss weder URL noch Token kennen (siehe unten)
- Verbindet immer direkt mit dem SMSEagle: Proxy-Variablen (`http_proxy`, `https_proxy`) der Site werden ignoriert
- Eigenes Log unter `~/var/log/smseagle_api_v2.log` (rotiert bei 2 MB, ohne Tokens)

## Installation

1. `mkp/smseagle_api_v2-1.2.1.mkp` installieren:
   *Setup > Maintenance > Extension packages* oder als Site-User `mkp add smseagle_api_v2-1.2.1.mkp && mkp enable smseagle_api_v2 1.2.1`
2. `omd restart apache` (damit die neue Regel in der GUI erscheint)
3. Auf dem SMSEagle einen API-Zugang anlegen: *Users > Access to API*, Token erzeugen, Rechte für SMS bzw. Anrufe vergeben.

Ohne MKP die Dateien aus `cmk25/local/` an dieselben Pfade unter `~/local/` der Site kopieren.

### Gateway einmal auf dem Server hinterlegen (empfohlen)

Damit Benutzer in ihren eigenen Regeln keine URL und keinen Token eintragen müssen:

1. Den Token im Passwortspeicher anlegen (*Setup > General > Passwords*), z. B. mit der ID `smseagle_api_token`.
   Der Eintrag muss nicht für Benutzer freigegeben sein, das Skript liest ihn direkt.
2. Die Datei [smseagle_api_v2.conf.example](smseagle_api_v2.conf.example) als `~/etc/smseagle_api_v2.conf` ablegen
   (Site-Benutzer, Rechte `600`) und URL und `token_id` anpassen.
3. Änderungen aktivieren. Das Skript liest neue Passwörter erst nach der Aktivierung.

Danach reicht in jeder Benachrichtigungsregel die Methode *SMSEagle API v2* mit Nachrichtentyp, URL und Token bleiben leer.
Mehrere Geräte lassen sich als weitere Abschnitte (`[wartung]`) anlegen und im Feld *Gateway profile* auswählen.

| Eintrag in der Datei | Bedeutung |
| --- | --- |
| `url`, `token_id` | Gerät und ID des Tokens im Passwortspeicher (Pflicht) |
| `token` | Token im Klartext, nur als Notlösung (das Skript warnt, wenn die Datei für andere lesbar ist) |
| `modem_no`, `verify_ssl` | Modem (Standard 1) und Zertifikatsprüfung (Standard an) |
| `failover_url`, `failover_token_id`, `failover_modem_no` | Ausweichgerät |
| `allow_rule_override` | `false`: Gateway-Angaben aus der Regel werden ignoriert, es gilt immer die Datei (Standard `true`) |

Regeln mit eigener URL **und** eigenem Token (wie bisher) bleiben gültig und haben Vorrang, solange das Profil
`allow_rule_override = false` nicht setzt. Fehlt die Datei und enthält die Regel kein Gateway, endet die Benachrichtigung mit
Exit-Code 2 und einer Meldung im Log.
Das Skript muss `smseagle_api_v2` heißen und ausführbar sein, sonst kommen die Regelparameter nicht an.

## Einrichten

**Setup > Notifications > Add notification rule**, Methode *SMSEagle API v2*:

| Parameter | Bedeutung |
| --- | --- |
| Message type | SMS, TTS-Anruf (Stimme kommt aus dem Profil, `voice_id`) oder WAV-Anruf (mit WAV-Datei-ID) |
| Message template | Vorbelegt mit `[$SERVICESHORTSTATE$] $HOSTNAME$/$SERVICEDESC$: $SERVICEOUTPUT$`. Bei Host-Meldungen stehen die Service-Makros für die Host-Daten (`$SERVICEDESC$` = "Host"). Feld entfernen = Standardtext, max. 160 Zeichen |

Gateway, URL, Token, Failover, Modem und Zertifikatsprüfung stehen nicht mehr im Formular. Sie kommen aus dem
Profil `default` in `~/etc/smseagle_api_v2.conf`. Regeln, die diese Werte noch enthalten (URL/Token,
`gateway_profile`), bleiben gültig und werden vom Skript weiter beachtet. Das Formular zeigt sie nur nicht an.
Bei TTS-Anrufen aus älteren Regeln wird die gespeicherte Voice-ID beim Bearbeiten durch `voice_id` aus dem Profil ersetzt.

### Empfänger (Pager-Adresse des Kontakts)

*Setup > Users > Benutzer bearbeiten > Pager address*, Teile mit `;` trennen:

| Eintrag | Bedeutung |
| --- | --- |
| `+491701234567` | Telefonnummer, mehrere mit `,`; alles außer `+` und Ziffern wird entfernt |
| `contacts:12,15` | Kontakt-IDs aus dem SMSEagle-Telefonbuch |
| `groups:3` | Gruppen-IDs aus dem SMSEagle-Telefonbuch |
| `+491701234567;groups:3` | gemischt |

### Beispielvorlagen

```text
[$NOTIFICATIONTYPE$] $HOSTNAME$/$SERVICEDESC$ ist $SERVICESHORTSTATE$: $SERVICEOUTPUT$
```

Für TTS-Anrufe lieber ausgeschrieben, ohne Klammern und Abkürzungen:

```text
Achtung. Dienst $SERVICEDESC$ auf $HOSTALIAS$ ist $SERVICESTATE$.
```

Eine Vorlage wird nicht gekürzt. Längere SMS verschickt das SMSEagle als mehrteilige Nachricht.

## Verhalten bei Fehlern

| Situation | Exit-Code | Checkmk |
| --- | --- | --- |
| Gerät nimmt an (HTTP 2xx) | 0 | erledigt |
| Gerät nicht erreichbar, Zeitüberschreitung, HTTP 5xx, 408, 429 | 1 | wiederholt später |
| Token falsch, Anfrage abgelehnt (übrige 4xx), Regel unvollständig, kein Gateway konfiguriert, Profil oder Passwortspeicher-Eintrag fehlt, keine Pager-Adresse | 2 | kein neuer Versuch |

Mit Ausweichgerät wird zuerst das erste, dann das zweite Gerät versucht. Wiederholt wird, sobald mindestens
eines nur vorübergehend gestört war. Eine Antwort mit HTTP 2xx gilt immer als Erfolg, damit die Nachricht
nicht doppelt über das Ausweichgerät geht. Meldet das Gerät einzelne Empfänger als fehlerhaft, steht das im Log.

## Testen

*Setup > Test notifications* bzw. am Dienst *Commands > Fake check results*, dann:

```bash
tail -f ~/var/log/smseagle_api_v2.log     # Plugin-Log
tail -f ~/var/log/notify.log              # Checkmk-Sicht inkl. Exit-Code
```

## Unterschiede zu älteren Versionen

Dieses Paket ersetzt die Varianten aus `CMK-Checks` (`smseagle-2.0`, `smseagle_api_v2`, `notifications/smseagle_api_v2`):

- Parameter werden so gelesen, wie Checkmk 2.4/2.5 sie übergibt. Passwörter und Auswahlfelder kommen dort
  auf mehrere Variablen verteilt an (`…_TOKEN_1`, `…_TOKEN_3_2`, `…_MESSAGE_TYPE_1`). Die alte Version las
  `NOTIFY_PARAMETER_PRIMARY_TOKEN`, das es nicht gibt, und brach deshalb immer ab. Außerdem kamen Versandart,
  Voice-ID und WAV-ID nie an.
- Vorübergehende Fehler liefern Exit-Code 1, damit Checkmk erneut zustellt. Bisher war es immer 2.
- Skriptname und Regelname sind beide `smseagle_api_v2`, das Regelset liegt im richtigen Pfad.
- Das Ausweichgerät ist eine eigene Gruppe, in der URL und Token Pflicht sind.

## Dateien

| Pfad | Zweck |
| --- | --- |
| `cmk25/local/share/check_mk/notifications/smseagle_api_v2` | Benachrichtigungsskript |
| `cmk25/local/lib/python3/cmk_addons/plugins/smseagle_api_v2/rulesets/smseagle_api_v2.py` | Regel *SMSEagle API v2* (`cmk.rulesets.v1`) |
| `smseagle_api_v2.conf.example` | Vorlage für `~/etc/smseagle_api_v2.conf` (Gateway-Profile) |
| `mkp/smseagle_api_v2-1.2.1.mkp` | Paket für Checkmk 2.5 mit Gateway-Profilen, ohne URL/Token im Regelformular (1.2.1) |
