#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 ha-timelimit contributors
# SPDX-License-Identifier: GPL-3.0-only
# Startskript der HA-App: PostgreSQL -> nginx (Ingress/Admin-UI) -> TimeLimit-Server
set -euo pipefail

OPTIONS=/data/options.json
PGDATA=/data/postgres
log() { echo "[timelimit] $*"; }

opt() { jq -r --arg k "$1" '.[$k] // "" | tostring' "$OPTIONS" 2>/dev/null || echo ""; }

ADMIN_TOKEN="$(opt admin_token)"
DATABASE_URL_OPT="$(opt database_url)"

if [[ -z "$ADMIN_TOKEN" ]]; then
  log "FEHLER: Option 'admin_token' ist leer. Bitte in der App-Konfiguration setzen."
  exit 1
fi
if (( ${#ADMIN_TOKEN} < 20 )); then
  log "WARNUNG: admin_token ist kurz. Bitte mindestens 20 zufällige Zeichen verwenden."
fi
if [[ -z "$(opt mail_whitelist)" ]]; then
  log "WARNUNG: mail_whitelist ist leer. Jeder kann Anmelde-Mails auslösen; eigene Adressen eintragen."
fi
if [[ "$(opt disable_signup)" != "true" ]]; then
  log "WARNUNG: disable_signup ist aus. Nach dem Anlegen der Familie einschalten."
fi

# ---------- PostgreSQL (eingebettet, nur wenn keine externe DB angegeben) ----------
PG_STARTED=0
if [[ -z "$DATABASE_URL_OPT" ]]; then
  mkdir -p "$PGDATA" /run/postgresql
  chown -R postgres:postgres "$PGDATA" /run/postgresql
  chmod 700 "$PGDATA"

  # Die Datenbank in /data bleibt bei Updates erhalten. Sie wird nur angelegt, wenn der
  # Ordner leer ist, und nie überschrieben.
  PG_BIN_MAJOR="$(postgres --version | sed -E 's/[^0-9]*([0-9]+).*/\1/')"
  if [[ -f "$PGDATA/PG_VERSION" ]]; then
    PG_DATA_MAJOR="$(cat "$PGDATA/PG_VERSION")"
    if [[ "$PG_DATA_MAJOR" != "$PG_BIN_MAJOR" ]]; then
      log "FEHLER: Die Datenbank stammt von PostgreSQL $PG_DATA_MAJOR, diese Version enthält $PG_BIN_MAJOR."
      log "        Die Daten bleiben unverändert. Bitte die vorherige Version der App wieder installieren."
      exit 1
    fi
  elif [[ -n "$(ls -A "$PGDATA")" ]]; then
    log "FEHLER: $PGDATA enthält Dateien, aber keine gültige Datenbank. Es wird nichts überschrieben."
    exit 1
  else
    log "Initialisiere neue PostgreSQL-Datenbank in $PGDATA ..."
    su-exec postgres initdb -D "$PGDATA" --encoding=UTF8 --locale=C.UTF-8 \
      --auth-local=trust --auth-host=trust >/dev/null
  fi

  # Nur der Systemnutzer postgres ist DB-Administrator. Der TimeLimit-Server erreicht
  # ausschließlich seine eigene Datenbank.
  cat > "$PGDATA/pg_hba.conf" <<'HBA'
local all       postgres               peer
host  timelimit timelimit 127.0.0.1/32 trust
HBA
  chown postgres:postgres "$PGDATA/pg_hba.conf"

  log "Starte PostgreSQL ..."
  su-exec postgres pg_ctl -D "$PGDATA" -w -t 60 \
    -o "-c listen_addresses=127.0.0.1 -c port=5432" -l "$PGDATA/postgres.log" start
  PG_STARTED=1

  if ! su-exec postgres psql -tAc "SELECT 1 FROM pg_roles WHERE rolname='timelimit'" | grep -q 1; then
    su-exec postgres psql -qc "CREATE ROLE timelimit LOGIN PASSWORD 'timelimit'"
  fi
  if ! su-exec postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='timelimit'" | grep -q 1; then
    su-exec postgres psql -qc "CREATE DATABASE timelimit OWNER timelimit ENCODING 'UTF8' TEMPLATE template0"
  fi
  export DATABASE_URL="postgres://timelimit:timelimit@127.0.0.1:5432/timelimit"

  # Sicherung vor jedem Start, also auch vor den Datenbank-Änderungen einer neuen
  # Server-Version. Die letzten 5 bleiben in /data/backup.
  if su-exec postgres psql -d timelimit -tAc "SELECT 1 FROM pg_tables WHERE schemaname='public' LIMIT 1" | grep -q 1; then
    mkdir -p /data/backup
    DUMP="/data/backup/timelimit-$(date +%Y%m%d-%H%M%S).sql.gz"
    if su-exec postgres pg_dump -d timelimit | gzip > "$DUMP.tmp"; then
      mv "$DUMP.tmp" "$DUMP"
      chmod 600 "$DUMP"
      log "Datenbank gesichert: $DUMP"
      ls -1t /data/backup/timelimit-*.sql.gz | tail -n +6 | xargs -r rm -f --
    else
      rm -f "$DUMP.tmp"
      log "FEHLER: Sicherung der Datenbank fehlgeschlagen. Start abgebrochen, Daten unverändert."
      su-exec postgres pg_ctl -D "$PGDATA" -m fast -w stop
      exit 1
    fi
  fi
else
  log "Nutze externe Datenbank aus Option 'database_url'."
  export DATABASE_URL="$DATABASE_URL_OPT"
fi

# ---------- Signatur-Secret (einmalig erzeugen, persistent) ----------
if [[ ! -s /data/sign_secret ]]; then
  openssl rand -hex 32 > /data/sign_secret
  chmod 600 /data/sign_secret
fi

# ---------- Umgebung für den TimeLimit-Server ----------
# Node lauscht nur intern; Port 8080 nach außen bedient nginx (HTTPS/HTTP)
export PORT=8081
export ADMIN_TOKEN
export SIGN_SECRET="$(cat /data/sign_secret)"
export MAIL_SENDER="$(opt mail_sender)"
export MAIL_IMPRINT="$(opt mail_imprint)"
export MAIL_WHITELIST="$(opt mail_whitelist)"
MAIL_TRANSPORT_OPT="$(opt mail_transport)"
[[ -n "$MAIL_TRANSPORT_OPT" ]] && export MAIL_TRANSPORT="$MAIL_TRANSPORT_OPT"
[[ "$(opt disable_signup)" == "true" ]] && export DISABLE_SIGNUP=yes || export DISABLE_SIGNUP=no
[[ "$(opt always_pro)" == "true" ]] && export ALWAYS_PRO=yes || export ALWAYS_PRO=no

if [[ "$(opt mail_to_log)" == "true" ]]; then
  # Upstream: NODE_ENV=development => Mails (Login-Codes) werden ins Log geschrieben statt versendet
  export NODE_ENV=development
  log "mail_to_log aktiv: Anmelde-Codes erscheinen im Log dieser App."
else
  export NODE_ENV=production
fi

# ---------- HTTPS (Zertifikate aus /ssl) ----------
ssl_path() { [[ "$1" == /* ]] && echo "$1" || echo "/ssl/$1"; }
CERTFILE="$(ssl_path "$(opt certfile)")"
KEYFILE="$(ssl_path "$(opt keyfile)")"
if [[ "$(opt ssl)" == "true" ]]; then
  if [[ ! -r "$CERTFILE" || ! -r "$KEYFILE" ]]; then
    log "FEHLER: ssl ist aktiv, aber $CERTFILE oder $KEYFILE fehlt."
    log "        Zertifikat z. B. mit der Let's-Encrypt-App erzeugen oder ssl ausschalten."
    exit 1
  fi
  LISTEN_SSL="ssl"
  # 497 = HTTP-Anfrage auf HTTPS-Port -> auf https umleiten ($http_host enthält den echten Host-Port)
  SSL_BLOCK="ssl_certificate ${CERTFILE}; ssl_certificate_key ${KEYFILE}; ssl_protocols TLSv1.2 TLSv1.3; ssl_session_cache shared:SSL:5m; ssl_session_timeout 1d; error_page 497 =301 https://\$http_host\$request_uri;"
  SCHEME=https
else
  LISTEN_SSL=""
  SSL_BLOCK=""
  SCHEME=http
fi

# ---------- nginx: Port 8080 (API) + Ingress 8099 (Admin-UI) ----------
ADMIN_BASIC="$(printf 'admin:%s' "$ADMIN_TOKEN" | base64 | tr -d '\n')"
sed -e "s|__ADMIN_BASIC__|${ADMIN_BASIC}|" \
    -e "s|__LISTEN_SSL__|${LISTEN_SSL}|" \
    -e "s|__SSL_BLOCK__|${SSL_BLOCK}|" \
    /etc/nginx/nginx.conf > /run/nginx/nginx.conf
nginx -t -q -c /run/nginx/nginx.conf
nginx -c /run/nginx/nginx.conf
log "API auf Port 8080 (${SCHEME}), Admin-UI auf Ingress-Port 8099."

# Erneuerte Zertifikate (Let's Encrypt) automatisch übernehmen
WATCH_PID=""
if [[ "$SCHEME" == https ]]; then
  (
    last="$(sha256sum "$CERTFILE" "$KEYFILE" 2>/dev/null)"
    while sleep 3600; do
      now="$(sha256sum "$CERTFILE" "$KEYFILE" 2>/dev/null)"
      if [[ "$now" != "$last" ]] && nginx -t -q -c /run/nginx/nginx.conf; then
        nginx -c /run/nginx/nginx.conf -s reload && log "Neues Zertifikat geladen."
        last="$now"
      fi
    done
  ) &
  WATCH_PID=$!
fi

# ---------- Sauberes Herunterfahren ----------
NODE_PID=""
shutdown() {
  log "Beende ..."
  [[ -n "$WATCH_PID" ]] && kill "$WATCH_PID" 2>/dev/null || true
  [[ -n "$NODE_PID" ]] && kill -TERM "$NODE_PID" 2>/dev/null && wait "$NODE_PID" 2>/dev/null || true
  nginx -c /run/nginx/nginx.conf -s quit 2>/dev/null || true
  [[ "$PG_STARTED" == 1 ]] && su-exec postgres pg_ctl -D "$PGDATA" -m fast -w stop || true
  exit 0
}
trap shutdown TERM INT

log "Starte TimeLimit-Server intern auf Port 8081 (Migrationen laufen automatisch) ..."
# Ohne root-Rechte und mit begrenztem Speicher, damit ein Angriff nicht HA mitreißt
su-exec node node --max-old-space-size=384 ./build/index.js &
NODE_PID=$!
set +e
wait "$NODE_PID"
RC=$?
NODE_PID=""
log "TimeLimit-Server beendet (Exit-Code $RC)."
[[ -n "$WATCH_PID" ]] && kill "$WATCH_PID" 2>/dev/null
[[ "$PG_STARTED" == 1 ]] && su-exec postgres pg_ctl -D "$PGDATA" -m fast -w stop
exit "$RC"
