#!/usr/bin/env bash
# Headless Chrome screenshots of the main pages (desktop + phone). Usage: scripts/screenshots.sh [base_url]
set -u
BASE=${1:-http://127.0.0.1:8787}
OUT=$(cd "$(dirname "$0")/.." && pwd)/screenshots
mkdir -p "$OUT"
shot() { # name path width height
  timeout 120 google-chrome --headless=new --no-sandbox --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
    --virtual-time-budget=8000 --window-size="$3,$4" --screenshot="$OUT/$1.png" "$BASE$2" >/dev/null 2>&1 && echo "$OUT/$1.png"
}
shot home / 1440 2200
shot picks "/picks" 1440 2600
shot tickets "/picks?tickets=1&book=Dabble&mode=hedge&size=12" 1440 2600
shot games /games 1440 1800
shot cappers /cappers 1440 1600
shot lab /lab 1440 2000
shot ledger /ledger 1440 1200
shot mobile_home / 390 2000
shot mobile_picks /picks 390 2200
shot mobile_tickets "/picks?tickets=1&book=Dabble&mode=hedge&size=12" 390 2200
