#!/bin/sh
# HGX Arcade one-command install: play sats first, real sats OFF.
set -e
cd "$(dirname "$0")"
mkdir -p data config
if command -v docker >/dev/null 2>&1; then
  ALLOW_REAL_SATS=0 docker compose up -d --build
else
  echo "Docker not found - running with python3 directly"
  ALLOW_REAL_SATS=0 DATA_DIR=./data python3 server.py &
fi
echo "HGX Arcade lobby: http://localhost:2121  (play sats, v18.0)"
echo "Quality score:    http://localhost:2121/api/audit"
