<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="custom_components/timelimit/brand/dark_logo@2x.png">
  <img alt="TimeLimit" src="custom_components/timelimit/brand/logo@2x.png" width="360">
</picture>

### Kindersicherung TimeLimit selbst betreiben – direkt in Home Assistant

[![Lizenz: GPL-3.0](https://img.shields.io/github/license/leinich/ha-timelimit?color=00796B)](LICENSE)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.12-41BDF5?logo=homeassistant&logoColor=white)](https://www.home-assistant.io)
[![Marketplace: Custom](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=leinich&repository=ha-timelimit&category=integration)
[![Architektur](https://img.shields.io/badge/arch-amd64%20%7C%20aarch64-lightgrey)](timelimit/config.yaml)
[![Letzter Commit](https://img.shields.io/github/last-commit/leinich/ha-timelimit)](https://github.com/leinich/ha-timelimit/commits/main)

</div>

> [!NOTE]
> **Inoffizielles Projekt.** Es stammt nicht vom TimeLimit-Entwickler Jonas Lochmann und
> wird von ihm nicht unterstützt. Fehler bitte [hier melden](https://github.com/leinich/ha-timelimit/issues),
> nicht dort.

## ✨ Was steckt drin?

<table>
<tr>
<td width="50%" valign="top">

### 🖥️ App (früher Add-on)

Der komplette [TimeLimit-Server](https://codeberg.org/timelimit/timelimit-server) in
Home Assistant – keine Cloud, keine Daten bei Dritten.

- TimeLimit-Server mit eingebauter PostgreSQL
- Admin-Oberfläche in der Seitenleiste
- HTTPS mit den Zertifikaten von Home Assistant
- Gehärtet für den Betrieb im Internet
- Datenbank-Sicherung vor jedem Start

[Dokumentation →](timelimit/DOCS.md)

</td>
<td width="50%" valign="top">

### 📊 Integration

Nutzungszeiten der Kinder als Sensoren – für Dashboards und Automationen.

- Einrichtung komplett über die Oberfläche
- Je Kind und Kategorie: genutzte Zeit, Restzeit, Status
- Zeit freigeben per Taster, Skript oder Automation
- Kategorien sperren und Limits aussetzen
- Neue Kategorien erscheinen automatisch

[Anleitung →](custom_components/timelimit/README.md)

</td>
</tr>
</table>

Beide Teile lassen sich auch einzeln verwenden.

## 🚀 Installation

### 1. App installieren

[![Repository zu Home Assistant hinzufügen](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fleinich%2Fha-timelimit)

<details>
<summary>Ohne Knopf: so geht's von Hand</summary>

**Einstellungen → Apps → App installieren → ⋮ → Repositorys** und
`https://github.com/leinich/ha-timelimit` hinzufügen.

</details>

1. **TimeLimit Server** installieren. Home Assistant baut das Image selbst
   (auf einem Raspberry Pi 10 bis 20 Minuten).
2. Unter **Konfiguration** ein `admin_token` setzen und die App starten.
3. Weiter mit der [Ersteinrichtung](timelimit/DOCS.md#ersteinrichtung).

> [!IMPORTANT]
> Vor einer Freigabe ins Internet den Abschnitt [Sicherheit](timelimit/DOCS.md#sicherheit)
> lesen und `disable_signup` sowie `mail_whitelist` setzen.

### 2. Integration installieren

[![Im Marketplace öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=leinich&repository=ha-timelimit&category=integration)

<details>
<summary>Ohne Knopf: so geht's von Hand</summary>

Im **Marketplace** unter **⋮ → Benutzerdefinierte Repositorys** die Adresse
`https://github.com/leinich/ha-timelimit` mit Typ **Integration** hinzufügen. Alternativ
`custom_components/timelimit` nach `/config/custom_components/` kopieren.

</details>

1. **TimeLimit** herunterladen und Home Assistant neu starten.
2. **Einstellungen → Geräte & Dienste → Integration hinzufügen → TimeLimit**.
3. Server-Adresse, den Code aus **Gerät hinzufügen** der TimeLimit-App und optional
   Elternteil und Passwort eingeben.

## 🧩 Beispiel

Eine Automation, die 30 Minuten Spielzeit freigibt, wenn die Hausaufgaben erledigt sind:

```yaml
actions:
  - action: timelimit.grant_extra_time
    data:
      device_id: <Gerät „Emma Spiele“>
      duration:
        minutes: 30
      only_today: true
```

Weitere Beispiele für Dashboards und Automationen in der
[Anleitung der Integration](custom_components/timelimit/README.md#beispiele).

## 🏗️ Aufbau

```mermaid
flowchart LR
    K[📱 Kinderhandys] -- HTTPS --> N
    E[📱 Elternhandys] -- HTTPS --> N
    subgraph App["Home Assistant App"]
        N[nginx] --> S[TimeLimit-Server]
        S --> P[(PostgreSQL)]
        A[Admin-Oberfläche] --> S
    end
    I[📊 Integration] -- Sync-API --> N
    I --> HA[Sensoren · Taster · Aktionen]
```

## 🔄 Updates

| Teil | Wie |
|---|---|
| App | erscheint unter **Einstellungen → Updates**, mit [Changelog](timelimit/CHANGELOG.md) |
| Integration | über den Marketplace |
| Neue TimeLimit-Version | `TIMELIMIT_SERVER_REF` in [`timelimit/Dockerfile`](timelimit/Dockerfile) auf einen neuen [Tag](https://codeberg.org/timelimit/timelimit-server/tags) setzen und `version` in [`config.yaml`](timelimit/config.yaml) erhöhen |

> [!WARNING]
> Die Daten liegen in der App. **Deinstallieren** löscht sie, und eine über ein anderes
> Repository installierte App startet mit leerer Datenbank. Vor Updates ein Backup anlegen.

## ✅ Getestet mit

| Komponente | Version |
|---|---|
| Home Assistant | 2026.12.2 |
| TimeLimit-Server | 2026-12-03 |

## 🔒 Sicherheit

Sicherheitslücken bitte **nicht** als öffentliches Issue melden, sondern wie in der
[Security Policy](SECURITY.md) beschrieben.

## 📄 Lizenz

[GPL-3.0](LICENSE) · TimeLimit ist Copyright © Jonas Lochmann. Server (AGPL-3.0) und
Admin-Oberfläche (GPL-3.0) werden beim Bauen unverändert geladen, die Berechnung der
Restzeit beruht auf der Android-App (GPL-3.0). Einzelheiten in [NOTICE.md](NOTICE.md).
