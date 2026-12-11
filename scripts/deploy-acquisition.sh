#!/usr/bin/env bash

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SERVICE="weather-acquisition.service"

sudo systemctl stop "$SERVICE" 2>/dev/null || true

sudo install -o root -g root -m 0644 \
    "$PROJECT_DIR/src/collector.py" \
    /opt/weather/acquisition/collector.py

sudo install -o root -g root -m 0644 \
    "$PROJECT_DIR/config/$SERVICE" \
    "/etc/systemd/system/$SERVICE"

sudo systemctl daemon-reload
sudo systemctl enable "$SERVICE"
sudo systemctl start "$SERVICE"

sudo systemctl status "$SERVICE" --no-pager
