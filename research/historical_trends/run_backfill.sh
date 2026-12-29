#!/bin/bash
cd "$(dirname "$0")"
python3 espn_backfill.py nba 2023-10-20 2026-11-23
python3 espn_backfill.py nhl 2023-10-08 2026-11-23
python3 espn_backfill.py cfb 2023-08-25 2026-11-23
python3 espn_backfill.py mlb 2022-04-06 2025-11-02
echo ALLDONE
