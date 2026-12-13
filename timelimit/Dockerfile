# syntax=docker/dockerfile:1
# SPDX-FileCopyrightText: 2026 ha-timelimit contributors
# SPDX-License-Identifier: GPL-3.0-only
#
# Home-Assistant-App: TimeLimit Server + Admin-UI + PostgreSQL in einem Container.
# Quellen: https://codeberg.org/timelimit/timelimit-server (Tag = Datum)
#          https://codeberg.org/timelimit/timelimit-server-ui

ARG TIMELIMIT_SERVER_REF=2026-12-03
# fester Stand statt master, damit ein Update nur bewusst passiert
ARG TIMELIMIT_UI_REF=d3bce8cae6257ef9e090328e4b044f13b84a86b4

# ---------- Stage 1: Server bauen (wie das Upstream-Dockerfile) ----------
FROM node:24-alpine AS server
ARG TIMELIMIT_SERVER_REF
RUN apk add --no-cache git
WORKDIR /usr/src/app
RUN git clone --depth 1 --branch "${TIMELIMIT_SERVER_REF}" \
      https://codeberg.org/timelimit/timelimit-server.git . \
 && mkdir -p docs/schema \
 && npm install --exclude=optional \
 && npm run build \
 && npm prune --omit=dev \
 && rm -rf ./src index.ts .git

# ---------- Stage 2: Admin-UI bauen (Parcel -> statische Dateien in dist/) ----------
# glibc-Image, weil Parcel native Binaries mitbringt
FROM node:20-bookworm-slim AS ui
ARG TIMELIMIT_UI_REF
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /ui
RUN git clone https://codeberg.org/timelimit/timelimit-server-ui.git . \
 && git checkout "${TIMELIMIT_UI_REF}" \
 && npm install \
 && npm run build

# ---------- Stage 3: Laufzeit ----------
FROM node:24-alpine
# PostgreSQL bleibt bei Version 17: Ein Wechsel der Hauptversion braucht eine Umstellung
# der Daten. run.sh startet in dem Fall nicht und lässt die Datenbank unverändert.
RUN apk upgrade --no-cache && apk add --no-cache bash jq su-exec nginx postgresql17 postgresql17-contrib openssl \
 && mkdir -p /run/postgresql /run/nginx \
 && chown postgres:postgres /run/postgresql \
 && rm -rf /usr/local/lib/node_modules /usr/local/bin/npm /usr/local/bin/npx /opt/yarn* /usr/local/bin/yarn*

COPY --from=server /usr/src/app /opt/timelimit-server
COPY --from=ui /ui/dist /opt/timelimit-ui
COPY nginx.conf /etc/nginx/nginx.conf
COPY run.sh /run.sh
RUN sed -i 's/\r$//' /run.sh /etc/nginx/nginx.conf && chmod +x /run.sh

WORKDIR /opt/timelimit-server
EXPOSE 8080 8099
CMD [ "/run.sh" ]
