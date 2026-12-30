#!/usr/bin/env python3
"""Build compact read-only inputs for FBQ-FS-20261229-1534-0096 calibration_probability_models.

Local lightweight step only (DuckDB, memory_limit=256MB, 1 thread). No SQLite, no bets,
no live files touched. Writes only inside research/freebuff_runs/fbq_fs_20261229_1534_0096_work/.
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/fbq_fs_20261229_1534_0096_work"
IN = WORK / "agent37_in"
IN.mkdir(parents=True, exist_ok=True)
HIST = ROOT / "research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_legs.parquet"
F3 = ROOT / "research/freebuff_runs/fbq880_work/f3_panel.parquet"
CUTOFF = "2026-12-26"
EXCLUDE_DATES = ("2026-11-28", "2026-11-29")

con = duckdb.connect()
con.execute("SET memory_limit='256MB'; SET threads=1;")

# 1) Historical real-vig-only panel (exclude synthetic zero-vig translated_main_fair)
hist_cols = [
    "sport", "season", "date", "gid", "entity", "player_key", "market", "side",
    "line", "alt_dist", "ask", "fair", "hit", "price_source",
    "f_min_games", "f_p_model", "f_p_market", f"f_early", "f_tempo", "f_pred_tempo",
    "f_neutral", "f_is_conf", "f_home_games", "f_away_games", "f_prior_over",
]
q_hist = f"""
SELECT {', '.join(hist_cols)}
FROM read_parquet('{HIST}')
WHERE price_source IN ('consensus_main','book_contract','book_game_contract')
  AND hit IS NOT NULL AND hit IN (0,1)
  AND ask IS NOT NULL AND fair IS NOT NULL
  AND ask > 0 AND ask < 1 AND fair > 0 AND fair < 1
  AND sport IN ('NBA','NFL','NHL','NCAAB')
  AND CAST(date AS VARCHAR) <= '{CUTOFF}'
  AND CAST(date AS VARCHAR) NOT IN ('{EXCLUDE_DATES[0]}','{EXCLUDE_DATES[1]}')
"""
h = con.execute(q_hist).fetchdf()
h.insert(0, "row_id", range(len(h)))
h.to_parquet(IN / "hist_realvig.parquet", index=False)
print("hist_realvig", h.shape, "seasons", sorted(h.season.unique()),
      "sports", h.sport.value_counts().to_dict(),
      "sources", h.price_source.value_counts().to_dict(), flush=True)

# 2) F3 Dec-2026 real Kalshi ask panel capped at cutoff (ET slate_date from game_start_utc ET)
f3_cols = [
    "snapshot_ts_utc", "sport", "series", "market_type", "ticker", "line", "strike_type",
    "game_key", "event_ticker", "game_id", "player", "team", "game_start_utc", "game_date_pt",
    "minutes_to_tip", "pregame", "side", "bid", "ask", "ask_valid", "mid", "volume",
    "open_interest", "model_p", "model_p_raw", "main_line_rank", "proj_minutes",
    "injury_status", "yes_sub_title", "kalshi_title", "slate_date", "result", "hit",
    "spread", "half_spread", "player_n", "entity",
]
q_f3 = f"""
SELECT {', '.join(f3_cols)}
FROM read_parquet('{F3}')
WHERE CAST(slate_date AS VARCHAR) <= '{CUTOFF}'
  AND pregame = TRUE AND ask_valid = TRUE
  AND bid > 0 AND ask > 0 AND ask < 1
  AND spread <= 0.05
  AND minutes_to_tip > 0
  AND hit IS NOT NULL AND hit IN (0,1)
  AND CAST(slate_date AS VARCHAR) NOT IN ('{EXCLUDE_DATES[0]}','{EXCLUDE_DATES[1]}')
"""
f = con.execute(q_f3).fetchdf()
f.insert(0, "row_id", range(len(f)))
f.to_parquet(IN / "f3_realask.parquet", index=False)
print("f3_realask", f.shape, "dates", f.slate_date.nunique(), f.slate_date.min(),
      f.slate_date.max(), "tickers", f.ticker.nunique(),
      "sports", f.sport.value_counts().to_dict(),
      "sides", f.side.value_counts().to_dict(), flush=True)

# coverage and leakage audit summary (lightweight)
f_small = f[["game_start_utc", "slate_date"]].copy()
f_small["et_date"] = (
    pd.to_datetime(f_small["game_start_utc"], utc=True).dt.tz_convert("America/New_York")
    .dt.date.astype(str)
)
et_match = float((f_small["et_date"] == f_small["slate_date"].astype(str)).mean())
audit = {
    "study_id": "FBQ-FS-20261229-1534-0096",
    "family": "calibration_probability_models",
    "cutoff": CUTOFF,
    "exclude_dates": list(EXCLUDE_DATES),
    "hist_rows_realvig": int(len(h)),
    "hist_by_source": h.price_source.value_counts().to_dict(),
    "hist_by_sport_season": {f"{k[0]}|{k[1]}": int(v) for k, v in
                             h.groupby(["sport", "season"]).size().items()},
    "hist_max_date": str(h["date"].max()),
    "f3_rows": int(len(f)),
    "f3_tickers": int(f.ticker.nunique()),
    "f3_et_dates": int(f.slate_date.nunique()),
    "f3_date_min": str(f.slate_date.min()),
    "f3_date_max": str(f.slate_date.max()),
    "f3_by_sport": f.sport.value_counts().to_dict(),
    "f3_et_date_match_from_game_start_utc": et_match,
    "f3_sides": f.side.value_counts().to_dict(),
    "f3_mid_na": int(f.mid.isna().sum()),
    "f3_minutes_to_tip_na": int(f.minutes_to_tip.isna().sum()),
    "f3_volume_na": int(f.volume.isna().sum()),
}
json.dump(audit, open(WORK / "build_inputs_summary.json", "w"), indent=2, default=str)
print(json.dumps(audit, indent=2, default=str)[:1800], flush=True)
con.close()
