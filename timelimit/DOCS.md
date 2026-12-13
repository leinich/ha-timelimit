# TimeLimit Server

Diese App betreibt den [TimeLimit-Server](https://codeberg.org/timelimit/timelimit-server)
für den „vernetzten Modus“ der TimeLimit-Android-App, inklusive PostgreSQL und der
[Admin-Oberfläche](https://codeberg.org/timelimit/timelimit-server-ui).

## Aufbau

| Teil | Wo |
|---|---|
| nginx (HTTPS) | Port **8080** im Container, nach außen der Host-Port aus *Netzwerk* (z. B. 8090) |
| TimeLimit-Server (Node.js) | intern 127.0.0.1:8081 |
| PostgreSQL 17 | intern, Daten unter `/data/postgres` |
| Admin-UI | Seitenleiste „TimeLimit Admin“ (Ingress) |

## Ersteinrichtung

1. Unter **Konfiguration** einen langen, zufälligen `admin_token` setzen und speichern.
2. App starten, im **Log** muss „API auf Port 8080 (https)“ stehen.
3. Test im Browser: `https://<dein-hostname>:<port>/time` liefert `{"ms":...}`.
4. In der TimeLimit-App gleich auf der **ersten Seite** (vor dem Akzeptieren)
   *benutzerdefinierten Server verwenden* wählen → `https://<dein-hostname>:<port>`.
   Das muss auf jedem Gerät geschehen und geht später nur per Neuinstallation.
   Danach *vernetzter Modus*. Ab Android 9 ist HTTPS Pflicht.
5. Mit der E-Mail-Adresse anmelden. Ist `mail_to_log` aktiv, steht der Anmelde-Code
   im **Log** dieser App.
6. Wenn alle Familien angelegt sind: `disable_signup` einschalten.

## HTTPS

| Option | Standard | Bedeutung |
|---|---|---|
| `ssl` | `true` | Port 8080 spricht HTTPS. `false` = reines HTTP. |
| `certfile` | `fullchain.pem` | Zertifikat (mit Zwischenzertifikaten) in `/ssl` |
| `keyfile` | `privkey.pem` | privater Schlüssel in `/ssl` |

- Die Standardnamen passen zur offiziellen **Let's-Encrypt**-App (und DuckDNS).
- Das Zertifikat muss auf den Namen ausgestellt sein, mit dem die Geräte den Server
  ansprechen (z. B. `home.example.com`), nicht auf die IP-Adresse.
- Ein HTTP-Aufruf auf den HTTPS-Port wird auf `https://` umgeleitet.
- Erneuerte Zertifikate übernimmt die App automatisch (Prüfung stündlich, kein Neustart nötig).
- Fehlt eine Zertifikatsdatei, startet die App nicht und schreibt den Grund ins Log.

Die Let's-Encrypt-App läuft nur einmal pro Start. Damit das Zertifikat nicht abläuft,
sie z. B. per Automation regelmäßig starten (`hassio.app_start` / `hassio.addon_start`
mit `core_letsencrypt`, etwa wöchentlich).

Für den Zugriff von unterwegs den Host-Port (z. B. 8090) im Router weiterleiten.

## Sicherheit

Vor der Portweiterleitung im Router einstellen:

1. `disable_signup`: **ein**, sobald die Familie angelegt ist.
2. `mail_whitelist`: nur die eigenen Adressen, z. B. `mama@example.com, papa@example.com`.
   Das gilt auch für die Anmeldung und das Zurücksetzen von Passwörtern.
3. `admin_token`: mindestens 20 zufällige Zeichen.
4. `ssl`: **ein**.
5. In der App-Übersicht **Watchdog** einschalten.

Was die App selbst tut:

- Von außen sind nur die Pfade der TimeLimit-App erreichbar. `/admin` gibt es
  ausschließlich über die HA-Seitenleiste.
- Anfragen sind je IP-Adresse begrenzt (Anmeldung und Kopplung 30 pro Minute, danach
  Status 429).
- Der TimeLimit-Server läuft ohne root-Rechte, mit höchstens 384 MB JavaScript-Speicher und
  nur mit Zugriff auf seine eigene Datenbank.

Solange `mail_to_log` aktiv ist, stehen Anmelde-Codes im Log. Wer das Log lesen kann, kann
damit ein Elternpasswort zurücksetzen.

Updates kommen nicht von selbst: Neue Server-Version in `Dockerfile`
(`TIMELIMIT_SERVER_REF`) eintragen und die `version` in `config.yaml` erhöhen. Auch ohne
neue Server-Version alle ein bis zwei Monate **Neu bauen**, damit nginx, Node.js und
PostgreSQL aktuell bleiben.

## Admin-Oberfläche

Seitenleiste → **TimeLimit Admin**. Als *Server-URL* die Adresse aus der Adresszeile
eintragen, aber ohne `index.html` am Ende, z. B.
`https://ha.example.com/api/hassio_ingress/AbC123...`.
Als Token den `admin_token` eintragen. (nginx setzt den Token für `/admin` ohnehin
selbst ein, die Seite ist nur für HA-Admins sichtbar.)

## Daten und Updates

Die eingebaute Datenbank liegt in `/data/postgres` und bleibt bei Updates erhalten.

- Vor jedem Start, also auch vor den Datenbank-Änderungen einer neuen Server-Version,
  sichert die App die Datenbank nach `/data/backup`. Die letzten 5 Sicherungen bleiben.
- Die Datenbank wird nur in einem leeren Ordner neu angelegt, nie überschrieben.
- Passt die Datenbank nicht zur enthaltenen PostgreSQL-Version (derzeit 17), startet die
  App nicht und lässt die Daten unverändert. Dann die vorherige Version wieder installieren.
- `backup: cold`: Für HA-Backups wird die App kurz angehalten, damit die Sicherung
  vollständig ist. Beim Update im Dialog **Backup erstellen** angehakt lassen.

Die Daten gehen verloren, wenn die App **deinstalliert** wird, und eine über ein anderes
Repository installierte App hat eigene, leere Daten.

## Externe Datenbank

`database_url` setzen (nur PostgreSQL, UTF-8). Dann wird die eingebaute DB nicht gestartet.
