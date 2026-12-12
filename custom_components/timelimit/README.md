# TimeLimit-Integration für Home Assistant

Liest Kinder, Kategorien und Nutzungszeiten aus einem selbst gehosteten
TimeLimit-Server und gibt auf Wunsch Zeit frei. Getestet mit Home Assistant 2026.12.2
und TimeLimit-Server 2026-12-03.

## Installation

1. Diesen Ordner `timelimit` nach `/config/custom_components/timelimit` kopieren
   (Samba-Freigabe `config`; den Ordner `custom_components` bei Bedarf anlegen).
2. Home Assistant neu starten.
3. **Einstellungen → Geräte & Dienste → Integration hinzufügen → TimeLimit**.

## Einrichtung

1. **Server-Adresse**, z. B. `https://home.example.com:8090`.
2. **Code**: In der TimeLimit-App auf einem Elterngerät **Gerät hinzufügen** wählen und
   die fünf Wörter eingeben. Danach erscheint „Home Assistant“ in der App als Gerät.
   Bitte dort nicht löschen und keinem Kind zuweisen.
3. **Elternteil und Passwort**, damit Home Assistant Zeit freigeben darf. Mit
   „Nur lesen“ gibt es nur Sensoren.

Unter **Konfigurieren** lassen sich Abrufintervall (Standard 60 s) und die Minuten des
Freigabe-Tasters (Standard 15) ändern. Die Adresse ändert man über **⋮ → Neu konfigurieren**.

## Geräte und Entitäten

Je Kind gibt es ein Gerät („Emma“) und je Kategorie ein weiteres („Emma Spiele“).
Neue und gelöschte Kategorien werden automatisch übernommen.

| Gerät | Entität | Bedeutung |
|---|---|---|
| Kind, Kategorie | Genutzt heute / diese Woche | Minuten, Woche ab Montag |
| Kind, Kategorie | Limits ausgesetzt bis | Zeitpunkt oder unbekannt |
| Kategorie | Restzeit | inkl. Extrazeit und Grenzen der Oberkategorie; unbekannt ohne Regel |
| Kategorie | Extrazeit, Tageslimit | Minuten |
| Kategorie | Status | siehe unten |
| Kategorie | Nutzbar | an, solange die Kategorie benutzt werden darf |
| Kategorie | Gesperrt (Schalter) | sperren und entsperren |
| Kategorie | 15 Minuten freigeben (Taster) | Extrazeit für heute |

Werte von **Status** für Automationen: `available`, `extra_time`, `limits_disabled`,
`blocked`, `blocked_time` (Sperrzeit), `time_over`, `session_pause`.

## Aktionen

| Aktion | Wirkung |
|---|---|
| `timelimit.grant_extra_time` | Zeit zusätzlich freigeben |
| `timelimit.set_extra_time` | Extrazeit auf einen Wert setzen, 0 entfernt sie |
| `timelimit.block_category` | sperren, optional mit Dauer |
| `timelimit.unblock_category` | entsperren |
| `timelimit.disable_limits` | Limits für Kind oder Kategorie aussetzen, 0 beendet das |

Im Skript- oder Automationseditor: **Aktion hinzufügen → TimeLimit → Extrazeit freigeben**,
Kategorie und Dauer auswählen.

Zeit für eine Unterkategorie erhält auch deren Oberkategorie, wie in der App.

## Beispiele

Automation: Meldung, wenn die Zeit aufgebraucht ist.

```yaml
alias: Emma Spielzeit aufgebraucht
triggers:
  - trigger: state
    entity_id: sensor.emma_spiele_status
    to: time_over
actions:
  - action: persistent_notification.create
    data:
      message: Emmas Spielzeit ist aufgebraucht.
```

Dashboard-Abschnitt (Entitätsnamen anpassen):

```yaml
type: grid
cards:
  - type: heading
    heading: Emma – Spiele
    icon: mdi:gamepad-variant
  - type: gauge
    entity: sensor.emma_spiele_genutzt_heute
    name: Heute genutzt
    min: 0
    max: 120
    needle: true
    severity:
      green: 0
      yellow: 45
      red: 60
  - type: tile
    entity: sensor.emma_spiele_restzeit
    name: Restzeit
  - type: tile
    entity: sensor.emma_spiele_status
    name: Status
  - type: tile
    entity: button.emma_spiele_15_minuten_freigeben
    name: +15 Minuten
  - type: tile
    entity: switch.emma_spiele_gesperrt
    name: Gesperrt
  - type: statistics-graph
    title: Nutzung pro Tag
    chart_type: bar
    period: day
    days_to_show: 14
    stat_types:
      - change
    entities:
      - sensor.emma_spiele_genutzt_heute
```

Das Balkendiagramm füllt sich erst ab der Einrichtung; die ersten Werte erscheinen nach
etwa einer Stunde. Die letzten sieben Tage stehen sofort im Attribut `last_days` von
„Genutzt heute“.

## Gut zu wissen

- **TimeLimit zählt nur Zeit, für die eine Regel gilt.** Eine Kategorie ohne Zeitlimit
  bleibt auf 0 Minuten. Wer dort nur messen will, legt in der App eine Regel mit
  24 Stunden an. Auch während ausgesetzter Limits wird nicht gezählt.
- Der Server kennt nur, was die Geräte der Kinder zuletzt gemeldet haben.
- Akku- und WLAN-Beschränkungen prüft das Gerät selbst, sie fehlen im Status.
- Das Elternpasswort wird nicht gespeichert, wohl aber ein abgeleiteter Schlüssel, mit dem
  sich Regeln ändern lassen. Er liegt wie alle Zugangsdaten in HA und damit auch in Backups.
- Nach einer Passwortänderung oder dem Löschen des Geräts fordert Home Assistant zur
  Neuanmeldung auf.
