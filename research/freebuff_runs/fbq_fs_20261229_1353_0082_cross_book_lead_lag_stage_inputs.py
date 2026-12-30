#!/usr/bin/env python3
"""Stage compact read-only inputs for FBQ-FS-20261229-1353-0082 cross-book lead-lag (ALL).

Lightweight control-plane step:
- reads derived parquet/jsonl only (no SQLite, no protected DBs)
- writes compact staged inputs under
  research/freebuff_runs/fbq_fs_20261229_1353_0082_cross_book_lead_lag_work/inputs/
- all dates restricted to ET slate_date <= 2026-12-26
- never modifies shared inputs
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import duckdb

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
WORK = HERE / "fbq_fs_20261229_1353_0082_cross_book_lead_lag_work"
INPUTS = WORK / "inputs"
T0 = time.time()

QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
BOOK_GLOB = str(ROOT / "data/odds_api_historical/game_snapshots/sport=*/*.parquet")
GAME_SERIES = (
    "'KXNBAGAME','KXNBASPREAD','KXNBATOTAL',"
    "'KXNCAAMBGAME','KXNCAAMBSPREAD','KXNCAAMBTOTAL',"
    "'KXNFLGAME','KXNFLSPREAD','KXNFLTOTAL',"
    "'KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL'"
)
SHARP_BOOKS = "'pinnacle','circasports','betonlineag','lowvig','matchbook','betfair_ex_eu'"
SOFT_BOOKS = "'draftkings','fanduel','betmgm','betrivers','williamhill_us','bovada'"
ALL_BOOKS = SHARP_BOOKS + "," + SOFT_BOOKS


def log(*a):
    print(f"[stage {time.time() - T0:6.1f}s]", *a, flush=True)


def main():
    INPUTS.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("SET memory_limit='380MB'; SET threads=1; SET preserve_insertion_order=false;")
    audit = {}

    # ------------------------------------------------------------------
    # 1. Kalshi pregame game-line ticks (side=yes rows carry both sides' quotes)
    # ------------------------------------------------------------------
    k_ticks = INPUTS / "kalshi_game_ticks.parquet"
    log("staging Kalshi game-line pregame ticks ...")
    con.execute(f"""
    COPY (
      SELECT snapshot_ts_utc, sport, series, event_ticker, ticker, game_id,
             line, strike_type, game_start_utc, minutes_to_tip, pregame,
             yes_bid, yes_ask, no_bid, no_ask, mid AS mid_yes,
             ask_valid AS ask_valid_yes,
             date(cast(game_start_utc as timestamptz) at time zone 'America/New_York') AS slate_date_et,
             date(cast(snapshot_ts_utc as timestamptz) at time zone 'America/New_York') AS snapshot_date_et
      FROM read_parquet('{QTL_GLOB}')
      WHERE series IN ({GAME_SERIES})
        AND side = 'yes'
        AND pregame
        AND date(cast(game_start_utc as timestamptz) at time zone 'America/New_York') <= DATE '2026-12-26'
        AND date(cast(snapshot_ts_utc as timestamptz) at time zone 'America/New_York') <= DATE '2026-12-26'
        AND date(cast(snapshot_ts_utc as timestamptz) at time zone 'America/New_York') >= DATE '2026-12-01'
        AND cast(snapshot_ts_utc as timestamptz) < cast(game_start_utc as timestamptz)
    ) TO '{k_ticks}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    r = con.execute(f"""SELECT count(*) rows, count(distinct ticker) tickers, count(distinct event_ticker) events,
        count(distinct snapshot_ts_utc) snaps, min(slate_date_et) dmin, max(slate_date_et) dmax,
        min(minutes_to_tip) mmin, max(minutes_to_tip) mmax
        FROM read_parquet('{k_ticks}')""").fetchdf().iloc[0].to_dict()
    audit["kalshi_game_ticks"] = {k: (int(v) if k not in ("dmin", "dmax") else str(v)) for k, v in r.items()}
    log("kalshi_game_ticks", audit["kalshi_game_ticks"])

    # ticker metadata (one row per ticker; team names/titles/lines for parsing)
    k_meta = INPUTS / "kalshi_game_meta.parquet"
    con.execute(f"""
    COPY (
      SELECT ticker, any_value(sport) sport, any_value(series) series,
             any_value(event_ticker) event_ticker, any_value(game_id) game_id,
             any_value(kalshi_title) kalshi_title, any_value(yes_sub_title) yes_sub_title,
             any_value(line) line, any_value(strike_type) strike_type,
             any_value(game_start_utc) game_start_utc,
             any_value(date(cast(game_start_utc as timestamptz) at time zone 'America/New_York')) slate_date_et
      FROM read_parquet('{QTL_GLOB}')
      WHERE series IN ({GAME_SERIES})
        AND side = 'yes'
        AND pregame
        AND date(cast(game_start_utc as timestamptz) at time zone 'America/New_York') <= DATE '2026-12-26'
        AND date(cast(snapshot_ts_utc as timestamptz) at time zone 'America/New_York') <= DATE '2026-12-26'
        AND date(cast(snapshot_ts_utc as timestamptz) at time zone 'America/New_York') >= DATE '2026-12-01'
        AND cast(snapshot_ts_utc as timestamptz) < cast(game_start_utc as timestamptz)
      GROUP BY ticker
    ) TO '{k_meta}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    log("kalshi_game_meta rows", con.execute(f"SELECT count(*) FROM read_parquet('{k_meta}')").fetchone()[0])

    # ------------------------------------------------------------------
    # 2. Book pregame game-line ticks (sharp set + selected retail books)
    # ------------------------------------------------------------------
    b_ticks = INPUTS / "book_game_ticks.parquet"
    log("staging book game-line pregame ticks ...")
    con.execute(f"""
    COPY (
      SELECT lower(sport) sport, snapshot_ts, event_id, commence_time, home_team, away_team,
             lower(bookmaker) bookmaker, market, outcome, point, price,
             date(cast(commence_time as timestamptz) at time zone 'America/New_York') AS slate_date_et,
             date(cast(snapshot_ts as timestamptz) at time zone 'America/New_York') AS snapshot_date_et
      FROM read_parquet('{BOOK_GLOB}')
      WHERE market IN ('h2h','spreads','totals')
        AND lower(bookmaker) IN ({ALL_BOOKS})
        AND cast(snapshot_ts as timestamptz) < cast(commence_time as timestamptz)
        AND date(cast(commence_time as timestamptz) at time zone 'America/New_York') BETWEEN DATE '2026-12-01' AND DATE '2026-12-26'
        AND date(cast(snapshot_ts as timestamptz) at time zone 'America/New_York') BETWEEN DATE '2026-12-01' AND DATE '2026-12-26'
    ) TO '{b_ticks}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    r = con.execute(f"""SELECT count(*) rows, count(distinct event_id) events, count(distinct snapshot_ts) snaps,
        count(distinct bookmaker) books, min(slate_date_et) dmin, max(slate_date_et) dmax
        FROM read_parquet('{b_ticks}')""").fetchdf().iloc[0].to_dict()
    audit["book_game_ticks"] = {k: (int(v) if k not in ("dmin", "dmax") else str(v)) for k, v in r.items()}
    audit["book_game_ticks"]["by_book"] = {
        str(k): int(v) for k, v in con.execute(
            f"SELECT bookmaker, count(*) FROM read_parquet('{b_ticks}') GROUP BY 1 ORDER BY 1").fetchall()}
    log("book_game_ticks", audit["book_game_ticks"])

    # ------------------------------------------------------------------
    # 3. Historical scores (all sports; for sigma and outcomes) + Dec-2026 outcomes
    # ------------------------------------------------------------------
    scores = INPUTS / "games_scores.parquet"
    log("staging game scores ...")
    con.execute(f"""
    COPY (
      SELECT 'NBA' sport, cast(gid as varchar) game_id,
             coalesce(strftime(cast(start_utc as timestamptz) at time zone 'America/New_York', '%Y-%m-%d'), date) AS date_et,
             cast(start_utc as varchar) start_utc,
             home AS home_code, home AS home_team, away AS away_code, away AS away_team,
             home_score, away_score, src, 'nba_games' source
      FROM read_parquet('{ROOT}/research/runpod_gpu/batch19_build/data/nba_games.parquet')
      WHERE date <= '2026-12-26' AND home_score IS NOT NULL AND away_score IS NOT NULL
      UNION ALL
      SELECT 'NHL', cast(gid as varchar),
             coalesce(strftime(cast(start_utc as timestamptz) at time zone 'America/New_York', '%Y-%m-%d'), date),
             cast(start_utc as varchar),
             home, home, away, away, home_score, away_score, src, 'nhl_games'
      FROM read_parquet('{ROOT}/research/runpod_gpu/batch19_build/data/nhl_games.parquet')
      WHERE date <= '2026-12-26' AND home_score IS NOT NULL AND away_score IS NOT NULL
      UNION ALL
      SELECT 'NFL', cast(game_id as varchar), gameday, NULL,
             home_team, home_team, away_team, away_team, home_score, away_score, location, 'nfl_games'
      FROM read_parquet('{ROOT}/research/runpod_gpu/batch19_build/data/nfl_games.parquet')
      WHERE gameday <= '2026-12-26' AND home_score IS NOT NULL AND away_score IS NOT NULL
      UNION ALL
      SELECT 'NCAAB', cast(game_id as varchar),
             strftime(cast(start_utc as timestamptz) at time zone 'America/New_York', '%Y-%m-%d'),
             cast(start_utc as varchar),
             home_abbr, home_name, away_abbr, away_name, home_score, away_score,
             cast(season as varchar), 'cbb_games'
      FROM read_parquet('{ROOT}/data/cbb/games.parquet')
      WHERE final AND home_score IS NOT NULL AND away_score IS NOT NULL
        AND cast(start_utc as timestamptz) < timestamptz '2026-12-27 12:00:00+00'
        AND date(cast(start_utc as timestamptz) at time zone 'America/New_York') <= DATE '2026-12-26'
    ) TO '{scores}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    r = con.execute(f"""SELECT sport, count(*) games, min(date_et) dmin, max(date_et) dmax
        FROM read_parquet('{scores}') GROUP BY 1 ORDER BY 1""").fetchdf().to_dict("records")
    audit["games_scores"] = r
    log("games_scores", r)

    # ------------------------------------------------------------------
    # 4. Kalshi game-line settled results from results.jsonl (NCAAB coverage)
    # ------------------------------------------------------------------
    res_pq = INPUTS / "results_kalshi_gamelines.parquet"
    log("staging results.jsonl game-line results ...")
    con.execute(f"""
    COPY (
      SELECT ticker, lower(result) AS result, status, cast(settled as varchar) AS settled
      FROM read_json_auto('{ROOT}/research/forward_tracker/results.jsonl', format='newline_delimited')
      WHERE regexp_extract(ticker, '^(KX[A-Z]+)', 1) IN ({GAME_SERIES})
    ) TO '{res_pq}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    audit["results_kalshi_gamelines"] = int(con.execute(f"SELECT count(*) FROM read_parquet('{res_pq}')").fetchone()[0])
    log("results_kalshi_gamelines", audit["results_kalshi_gamelines"])

    # ------------------------------------------------------------------
    # 5. F3 coverage audit (streaming-only, lightweight columns; ET dates)
    # ------------------------------------------------------------------
    log("auditing F3 quote_time_log + results.jsonl coverage ...")
    qtl_cov = con.execute(f"""
      SELECT count(*) rows, count(distinct ticker) tickers, count(distinct snapshot_ts_utc) snaps,
             min(date(cast(snapshot_ts_utc as timestamptz) at time zone 'America/New_York')) dmin,
             max(date(cast(snapshot_ts_utc as timestamptz) at time zone 'America/New_York')) dmax,
             count(distinct date(cast(snapshot_ts_utc as timestamptz) at time zone 'America/New_York')) n_dates
      FROM read_parquet('{QTL_GLOB}')
      WHERE pregame
        AND date(cast(snapshot_ts_utc as timestamptz) at time zone 'America/New_York') <= DATE '2026-12-26'
    """).fetchdf().iloc[0].to_dict()
    res_cov = con.execute(f"""
      SELECT count(*) rows,
             count(distinct ticker) tickers,
             count(*) FILTER (WHERE lower(result) IN ('yes','no')) binary_rows,
             count(distinct date(cast(settled as timestamptz) at time zone 'America/New_York')) n_dates
      FROM read_json_auto('{ROOT}/research/forward_tracker/results.jsonl', format='newline_delimited')
      WHERE lower(result) IN ('yes','no')
        AND date(cast(settled as timestamptz) at time zone 'America/New_York') <= DATE '2026-12-26'
    """).fetchdf().iloc[0].to_dict()
    n_snaps = len(list((ROOT / "research/model_continuous/quote_time_log/log").glob("snap_*.parquet")))
    audit["f3_coverage"] = {
        "quote_time_log_snap_files": int(n_snaps),
        "qtl_pregame_rows": int(qtl_cov["rows"]),
        "qtl_unique_tickers": int(qtl_cov["tickers"]),
        "qtl_snapshot_ids": int(qtl_cov["snaps"]),
        "qtl_dates": int(qtl_cov["n_dates"]),
        "qtl_date_min": str(qtl_cov["dmin"]),
        "qtl_date_max": str(qtl_cov["dmax"]),
        "results_jsonl_binary_rows": int(res_cov["binary_rows"]),
        "results_jsonl_tickers": int(res_cov["tickers"]),
        "results_jsonl_dates": int(res_cov["n_dates"]),
        "f3_gate_15_dates_23k_legs": bool(int(qtl_cov["n_dates"]) >= 15 and int(qtl_cov["tickers"]) >= 23000),
    }
    log("f3_coverage", audit["f3_coverage"])

    with open(INPUTS / "staging_audit.json", "w") as fh:
        json.dump(audit, fh, indent=1, default=str)

    total = sum(f.stat().st_size for f in INPUTS.iterdir() if f.is_file())
    log("staged input bytes", total)
    for f in sorted(INPUTS.iterdir()):
        if f.is_file():
            log(f"  {f.name:36s} {f.stat().st_size/1e6:8.2f} MB")


if __name__ == "__main__":
    main()
