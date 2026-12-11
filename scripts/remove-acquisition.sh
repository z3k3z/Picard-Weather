#!/usr/bin/env bash

set -euo pipefail

SERVICE="weather-acquisition.service"

if systemctl cat "$SERVICE" >/dev/null 2>&1; then
    sudo systemctl stop "$SERVICE"
    sudo systemctl disable "$SERVICE"
fi

sudo rm -f "/etc/systemd/system/$SERVICE"
sudo systemctl daemon-reload

sudo rm -f /opt/weather/acquisition/collector.py

if [ -d /opt/weather/acquisition ]; then
    sudo rmdir /opt/weather/acquisition
fi

echo "Native acquisition deployment removed."
echo "Raw data preserved at /var/lib/weather/raw/"
