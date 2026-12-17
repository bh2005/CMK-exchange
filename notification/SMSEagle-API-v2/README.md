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
- Verbindet immer direkt mit dem SMSEagle: Proxy-Variablen (`http_proxy`, `https_proxy`) der Site werden ignoriert
- Eigenes Log unter `~/var/log/smseagle_api_v2.log` (rotiert bei 2 MB, ohne Tokens)

## Installation

1. `mkp/smseagle_api_v2-1.1.2.mkp` installieren:
   *Setup > Maintenance > Extension packages* oder als Site-User `mkp add smseagle_api_v2-1.1.2.mkp && mkp enable smseagle_api_v2 1.1.2`
2. `omd restart apache` (damit die neue Regel in der GUI erscheint)
3. Auf dem SMSEagle einen API-Zugang anlegen: *Users > Access to API*, Token erzeugen, Rechte für SMS bzw. Anrufe vergeben.

Ohne MKP die Dateien aus `cmk25/local/` an dieselben Pfade unter `~/local/` der Site kopieren.
Das Skript muss `smseagle_api_v2` heißen und ausführbar sein, sonst kommen die Regelparameter nicht an.

## Einrichten

**Setup > Notifications > Add notification rule**, Methode *SMSEagle API v2*:

| Parameter | Bedeutung |
| --- | --- |
| SMSEagle URL | Basis-URL des Geräts, z. B. `https://smseagle.example.com` |
| Access token | API-Token, direkt oder aus dem Passwortspeicher |
| Failover device | Optional: URL und Token des zweiten Geräts, dazu auf Wunsch eine eigene Modemnummer |
| Message type | SMS, TTS-Anruf (mit Voice-Model-ID) oder WAV-Anruf (mit WAV-Datei-ID) |
| Modem number | Modem, über das gesendet wird (Standard 1) |
| Certificate verification | Aus nur bei selbstsignierten Zertifikaten |
| Message template | Optional: eigener Text, sonst `[CRIT] host/service: output` (max. 160 Zeichen) |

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
| Token falsch, Anfrage abgelehnt (übrige 4xx), Regel unvollständig, keine Pager-Adresse | 2 | kein neuer Versuch |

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
| `mkp/smseagle_api_v2-1.1.2.mkp` | Paket für Checkmk 2.5 |
