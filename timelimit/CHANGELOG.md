# Changelog

## 2026.12.13-1

- **Datenbank bleibt bei Updates erhalten**
  - Vor jedem Start, also auch vor den Datenbank-Änderungen einer neuen Server-Version,
    wird die Datenbank nach `/data/backup` gesichert. Die letzten 5 Sicherungen bleiben.
  - Die Datenbank wird nur in einem leeren Ordner angelegt und nie überschrieben.
  - Passt die Datenbank nicht zur PostgreSQL-Version der App, startet die App nicht und
    lässt die Daten unverändert.
- App-Symbol und Logo von TimeLimit (GPL-3.0) im App-Store

## 2026.12.12-1

Sicherheitsupdate, empfohlen vor einer Freigabe ins Internet.

- `/admin` ist von außen nicht mehr erreichbar, nur noch über die HA-Seitenleiste
- Anfragen sind je IP-Adresse begrenzt, Anmeldung und Kopplung auf 30 pro Minute
- Der TimeLimit-Server läuft ohne root-Rechte, mit begrenztem Speicher und nur mit Zugriff
  auf seine eigene Datenbank
- Fehlerseiten verraten keine internen Pfade mehr
- npm aus dem Image entfernt, Systempakete werden beim Bauen aktualisiert
- Admin-Oberfläche auf einen festen Stand gesetzt statt `master`
- Warnungen im Log bei kurzem `admin_token`, leerer `mail_whitelist` und offener
  Registrierung
- Watchdog-Unterstützung (in der App einschalten)

## 2026.12.03-2

- HTTPS mit den Zertifikaten aus `/ssl` (Option `ssl`, Standard: ein)
- Erneuerte Zertifikate werden ohne Neustart übernommen

## 2026.12.03-1

- Erste Version: TimeLimit-Server 2026-12-03, PostgreSQL 17 und Admin-Oberfläche
  in der HA-Seitenleiste
