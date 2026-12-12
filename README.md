# TimeLimit für Home Assistant

Betreibt den Kindersicherungs-Server [TimeLimit](https://timelimit.io) zu Hause in Home
Assistant und macht Nutzungszeiten für Dashboards und Automationen verfügbar.

> **Inoffizielles Projekt.** Es stammt nicht vom TimeLimit-Entwickler Jonas Lochmann und
> wird von ihm nicht unterstützt. Fehler bitte hier melden, nicht dort.

| Teil | Ordner | Aufgabe |
|---|---|---|
| **App** (früher Add-on) | [timelimit](timelimit/DOCS.md) | TimeLimit-Server, PostgreSQL und Admin-Oberfläche |
| **Integration** | [custom_components/timelimit](custom_components/timelimit/README.md) | Sensoren je Kind und Kategorie, Zeit per Skript freigeben |

Beide Teile lassen sich einzeln verwenden. Getestet mit Home Assistant 2026.12.2 und
TimeLimit-Server 2026-12-03.

## App installieren

Voraussetzung: Home Assistant OS auf amd64 oder aarch64.

1. **Einstellungen → Apps → App installieren → ⋮ → Repositorys** und
   `https://github.com/leinich/ha-timelimit` hinzufügen.
2. **TimeLimit Server** installieren. Home Assistant baut das Image selbst, auf einem
   Raspberry Pi dauert das 10 bis 20 Minuten.
3. Unter **Konfiguration** ein `admin_token` setzen und die App starten.
4. Weiter mit der [Ersteinrichtung](timelimit/DOCS.md#ersteinrichtung).

Vor einer Freigabe ins Internet bitte den Abschnitt
[Sicherheit](timelimit/DOCS.md#sicherheit) lesen.

Ohne GitHub geht es auch: den Ordner `timelimit/` nach `/addons/timelimit/` kopieren und im
App-Store nach Updates suchen. Eine so installierte App hat eine eigene Datenbank. Beim
Wechsel zwischen beiden Wegen werden die Daten nicht übernommen.

## Integration installieren

1. Im Marketplace (HACS) unter **⋮ → Benutzerdefinierte Repositorys** dieselbe Adresse mit
   Typ **Integration** hinzufügen und **TimeLimit** herunterladen. Alternativ
   `custom_components/timelimit` nach `/config/custom_components/` kopieren.
2. Home Assistant neu starten.
3. **Einstellungen → Geräte & Dienste → Integration hinzufügen → TimeLimit**.

Einrichtung, Entitäten und Beispiele stehen in der
[Anleitung der Integration](custom_components/timelimit/README.md).

## Neue TimeLimit-Version übernehmen

In `timelimit/Dockerfile` `TIMELIMIT_SERVER_REF` auf einen neuen
[Tag](https://codeberg.org/timelimit/timelimit-server/tags) setzen und `version` in
`timelimit/config.yaml` erhöhen. Vorher ein Backup anlegen: Änderungen an der Datenbank
lassen sich nicht zurücknehmen.

## Lizenz

[GPL-3.0](LICENSE). TimeLimit ist Copyright (C) Jonas Lochmann; Server (AGPL-3.0) und
Admin-Oberfläche (GPL-3.0) werden beim Bauen unverändert geladen. Die Berechnung der
Restzeit beruht auf der Android-App (GPL-3.0). Einzelheiten in [NOTICE.md](NOTICE.md).
