#!/usr/bin/env python3
"""FBQ-FS-20261229-1856-0143: prep / coverage audit for matchup_dominant_side (ALL).

Read-only inputs (no SQLite, no DB opened, no bets/orders/APIs):
  - data/cbb/games.parquet (for NCAAB label check only; read in analyze step)
  - research/freebuff_runs/fbq_fs_20261228_1733_0019_work/entry_panel.parquet
  - research/freebuff_runs/fbq_fs_20261229_1735_0119_work/{panel,games}.parquet
  - research/model_continuous/quote_time_log/log/*.parquet (read-only parquet scan, 200 MB cap)
  - research/forward_tracker/results.jsonl (streamed line by line)
Outputs (inside this study's work dir only):
  - coverage_audit.json
  - panel_meta.json
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research/freebuff_runs"
IN_WORK = RUN / "fbq_fs_20261229_1735_0119_work"
EP_PATH = RUN / "fbq_fs_20261228_1733_0019_work/entry_panel.parquet"
PANEL_PATH = IN_WORK / "panel.parquet"
GAMES_PATH = IN_WORK / "games.parquet"
WORK = RUN / "fbq_fs_20261229_1856_0143_work"
WORK.mkdir(parents=True, exist_ok=True)

STUDY_ID = "FBQ-FS-20261229-1856-0143"
MAX_DATE = "2026-12-26"
MIN_DATE = "2026-12-03"
SNAP_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
T0 = time.time()


def main():
    # 1) quote_time_log coverage (full multi-date F3 Dec-2026 window, <= cutoff)
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='200MB'; SET threads=1; PRAGMA disable_progress_bar;")
    q = f"""
    SELECT COUNT(*) AS n_rows,
           COUNT(DISTINCT ticker) AS n_tickers,
           COUNT(DISTINCT ticker || '|' || side) AS n_legs,
           COUNT(DISTINCT game_key) AS n_games,
           COUNT(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS n_et_dates,
           MIN(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS d0,
           MAX(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS d1,
           SUM(CASE WHEN CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '{MAX_DATE}' THEN 1 ELSE 0 END) AS rows_le_max
    FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
    WHERE pregame AND market_type IN ('moneyline','spread','total') AND ask_valid
      AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '{MAX_DATE}'
    """
    snap = con.execute(q).fetchdf().iloc[0].to_dict()
    snap["n_rows"] = int(snap["n_rows"])
    snap["n_tickers"] = int(snap["n_tickers"])
    snap["n_legs"] = int(snap["n_legs"])
    snap["n_games"] = int(snap["n_games"])
    snap["n_et_dates"] = int(snap["n_et_dates"])
    snap["d0"] = str(snap["d0"])
    snap["d1"] = str(snap["d1"])
    snap["rows_le_max"] = int(snap["rows_le_max"])
    con.close()

    # 2) results.jsonl streamed coverage
    n_rows = 0
    n_set = 0
    n_dec_le = 0
    tk = set()
    dates = set()
    with open(RESULTS_PATH) as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            n_rows += 1
            t = r.get("ticker")
            if t:
                tk.add(t)
            if r.get("settled"):
                n_set += 1
                sd = str(r.get("settled"))[:10]
                dates.add(sd)
                if MIN_DATE <= sd <= MAX_DATE:
                    n_dec_le += 1

    # 3) entry panel + study panel/games coverage
    ep = pd.read_parquet(EP_PATH)
    panel = pd.read_parquet(PANEL_PATH)
    games = pd.read_parquet(GAMES_PATH)
    ep_by_sport = {str(k): int(v) for k, v in ep.groupby("sport").size().items()}
    ep_graded_by_sport = {str(k): int(v) for k, v in ep[ep["y"].notna()].groupby("sport").size().items()}
    panel_by_sport = {str(k): int(v) for k, v in panel.groupby("sport").size().items()}
    panel_graded_by_sport = {str(k): int(v) for k, v in panel[panel["y"].notna()].groupby("sport").size().items()}
    games_by_sport = {str(k): int(v) for k, v in games.groupby("sport").size().items()}

    coverage = {
        "study_id": STUDY_ID,
        "built_at_utc": pd.Timestamp.now("UTC").isoformat(),
        "max_allowed_date_et": MAX_DATE,
        "min_date_et": MIN_DATE,
        "quote_time_log": {
            "pregame_game_markets_le_max_date": snap,
            "n_et_dates": snap["n_et_dates"],
            "n_legs": snap["n_legs"],
            "n_games": snap["n_games"],
            "n_rows": snap["n_rows"],
        },
        "results_jsonl": {
            "path": str(RESULTS_PATH.relative_to(ROOT)),
            "n_rows": n_rows,
            "n_settled_rows": n_set,
            "n_unique_tickers": len(tk),
            "n_settled_dec_le_cutoff": n_dec_le,
            "settled_date_min": min(dates) if dates else None,
            "settled_date_max": max(dates) if dates else None,
            "settled_dates_dec_le_cutoff": sorted([d for d in dates if MIN_DATE <= d <= MAX_DATE]),
        },
        "entry_panel": {
            "path": str(EP_PATH.relative_to(ROOT)),
            "source": "FBQ-FS-20261228-1733-0019 derived panel; real Kalshi yes/no bid/ask; ET slate date; y graded",
            "n_rows": int(len(ep)),
            "n_graded": int(ep["y"].notna().sum()),
            "n_et_dates": int(ep["sd"].nunique()),
            "et_date_min": str(ep["sd"].min()),
            "et_date_max": str(ep["sd"].max()),
            "by_sport": ep_by_sport,
            "graded_by_sport": ep_graded_by_sport,
        },
        "study_panel": {
            "path": str(PANEL_PATH.relative_to(ROOT)),
            "games_path": str(GAMES_PATH.relative_to(ROOT)),
            "source": "FBQ-FS-20261229-1735-0119 prepared panel (moneyline+spread, real Kalshi yes/no, ET sd, y graded; favorite/model flags)",
            "n_rows": int(len(panel)),
            "n_graded": int(panel["y"].notna().sum()),
            "n_game_keys": int(panel["game_key"].nunique()),
            "n_two_team_games": int(len(games)),
            "n_model_ok_games": int(games["model_ok"].fillna(False).astype(bool).sum()),
            "n_et_dates": int(panel["sd"].nunique()),
            "et_date_min": str(panel["sd"].min()),
            "et_date_max": str(panel["sd"].max()),
            "market_type_counts": {str(k): int(v) for k, v in panel["market_type"].value_counts().items()},
            "by_sport": panel_by_sport,
            "graded_by_sport": panel_graded_by_sport,
            "games_by_sport": games_by_sport,
            "one_team_side_games_excluded_from_favorite_model": int(panel["game_key"].nunique() - games["game_key"].nunique()),
            "one_team_side_rows": int(panel[~panel["game_key"].isin(set(games["game_key"]))].shape[0]),
            "one_team_side_rows_graded": int(panel[(~panel["game_key"].isin(set(games["game_key"]))) & panel["y"].notna()].shape[0]),
        },
        "gate_15_dates_23k_legs": bool(snap["n_et_dates"] >= 15 and snap["n_legs"] >= 23000),
        "synthetic_ask_used": False,
        "note": "Real Kalshi entry snapshots only; fs_parlay_legs translated_main_fair not used. Focus sport ALL.",
    }
    (WORK / "coverage_audit.json").write_text(json.dumps(coverage, indent=2, default=str) + "\n")

    panel_meta = {
        "study_id": STUDY_ID,
        "family": "matchup_dominant_side",
        "focus_sport": "ALL",
        "cutoff_et": MAX_DATE,
        "split": {"fit_end": "2026-12-12", "test_start": "2026-12-13"},
        "entry_rule": "one snapshot per game (minutes_to_tip in (10,120] closest to 60, width<=5c, real Kalshi yes/no bid/ask)",
        "entry_source": str(EP_PATH.relative_to(ROOT)),
        "panel_source": str(PANEL_PATH.relative_to(ROOT)),
        "games_source": str(GAMES_PATH.relative_to(ROOT)),
        "model": "walk-forward per-sport Ridge margin model (strictly prior ET dates), dominant team = predicted margin winner; features: l5/l10 margin, win, total, rest, b2b, prior_n, neutral",
        "n_et_dates": int(panel["sd"].nunique()),
        "date_min": str(panel["sd"].min()),
        "date_max": str(panel["sd"].max()),
        "n_rows": int(len(panel)),
        "n_graded": int(panel["y"].notna().sum()),
        "n_two_team_games": int(len(games)),
        "n_model_ok_games": int(games["model_ok"].fillna(False).astype(bool).sum()),
    }
    (WORK / "panel_meta.json").write_text(json.dumps(panel_meta, indent=2, default=str) + "\n")
    print("prep audit done", round(time.time() - T0, 1), "s",
          "gate=", coverage["gate_15_dates_23k_legs"],
          "panel_rows=", coverage["study_panel"]["n_rows"],
          "graded=", coverage["study_panel"]["n_graded"])


if __name__ == "__main__":
    main()
