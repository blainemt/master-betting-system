#!/usr/bin/env bash
# CLA-067 reproduction notes: the jq passes that built the extracts and results in this folder.
# Read-only on data/. Writes only into this folder. No SQLite, no network, no production code.
# The commands were run one at a time in the session on 2026-12-26 (Python and DuckDB were not
# permitted in the runner, so everything is jq). This file was NOT executed as a script; the
# long jq programs are stored next to it as q01..q04 *.jq and were pasted inline when run.
# In the session the stat name in q03 was hard-coded ("reb", "ast", "tpm", "pts"), one run each.
set -euo pipefail
OUT=research/claude_architect/reports/CLA-067_scripts
SUM=data/raw/nba_v2/summary
PANEL=research/claude_architect/reports/CLA-053_scripts/nba_panel_box.jsonl

# 1. Per-game extract: box lines plus play-by-play proxy counts (344 games, 2026-10-20..2026-12-25 ET).
cat $SUM/*.json | jq -c "$(cat $OUT/q01_extract_pg.jq)" > $OUT/pg.jsonl

# 2. Strictly prior-game features per player-game (2,927 rows, 35 dates, 284 players).
jq -s -c "$(cat $OUT/q02_features.jq)" $OUT/pg.jsonl > $OUT/feat.jsonl

# 3. Tier 1: walk-forward ablation against the in-report box-rate baseline, one run per stat.
for S in reb ast tpm pts; do
  jq -s -c --arg S "$S" "$(cat $OUT/q03_tier1_ablation.jq)" $OUT/feat.jsonl > $OUT/res_$S.jsonl
done

# 4. Tier 2: ablation against the production calibrated probability on real Kalshi legs (Dec 3-25).
jq -s -c "$(cat $OUT/q04_tier2_real_legs.jq)" $OUT/feat.jsonl $PANEL > $OUT/res_tier2_real_legs.jsonl

# Outputs:
#   pg.jsonl                    one row per game
#   feat.jsonl                  one row per eligible player-game: mu (baseline means), y (actuals), f (features)
#   res_{reb,ast,tpm,pts}.jsonl one row per region x feature (lo = floors, hi = ceilings, mid = Dabble-style)
#   res_tier2_real_legs.jsonl   one row per market x feature
