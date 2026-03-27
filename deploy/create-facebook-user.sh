#!/usr/bin/env bash
set -euo pipefail

APP_USER="facebook"
APP_GROUP="facebook"
APP_DIR="/opt/facebook-app"

if ! getent group "$APP_GROUP" >/dev/null; then
  sudo groupadd --system "$APP_GROUP"
fi

if ! id -u "$APP_USER" >/dev/null 2>&1; then
  sudo useradd \
    --system \
    --gid "$APP_GROUP" \
    --home-dir "$APP_DIR" \
    --create-home \
    --shell /usr/sbin/nologin \
    "$APP_USER"
fi

sudo mkdir -p "$APP_DIR"
sudo chown -R "$APP_USER:$APP_GROUP" "$APP_DIR"
sudo chmod 750 "$APP_DIR"

echo "Utente di servizio pronto: $APP_USER"
echo "Directory applicazione: $APP_DIR"