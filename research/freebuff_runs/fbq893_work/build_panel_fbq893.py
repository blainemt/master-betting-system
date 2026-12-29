#!/usr/bin/env python3
"""FBQ-893 panel builder (adapts XRES-037 build_panel.py; read-only inputs).

Writes new files only to research/freebuff_runs/fbq893_work/.
Reads quote_time_log parquet (full multi-date) + results.jsonl (yes/no only).
ET slate_date from game_start_utc -> America/New_York; Nov 28-29 excluded;
translated synthetic rows dropped; spread <= 0.05 entries; DNP/void excluded.
"""
import json
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/fbq893_work"
GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RES = ROOT / "research/forward_tracker/results.jsonl"

TARGET_BINS = [(135.0, 270.0, 180), (75.0, 135.0, 90), (45.0, 75.0, 60),
               (22.5, 45.0, 30), (0.0, 22.5, 15)]


def load_results():
    yes_no, excluded = {}, {}
    with open(RES) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            t, res = r.get("ticker"), r.get("result")
            if not t:
                continue
            if res in ("yes", "no"):
                yes_no[t] = res
            else:
                excluded[t] = res
    return yes_no, excluded


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    yes_no, excluded = load_results()
    rd = pd.DataFrame({"ticker": list(yes_no.keys()), "result": list(yes_no.values())})
    con = duckdb.connect()
    con.register("res", rd)
    con.execute("SET memory_limit='900MB'")
    con.execute("SET threads=2")
    con.execute("SET temp_directory='/tmp/fbq893_duck_tmp'")
    con.execute("SET preserve_insertion_order=false")
    con.execute(f"""
        CREATE TABLE raw AS
        SELECT CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
               sport, series, market_type, ticker, game_key AS gid,
               CAST(game_start_utc AS TIMESTAMPTZ) AS gst,
               minutes_to_tip, pregame, side, bid, ask, ask_valid,
               yes_bid, yes_ask, no_bid, no_ask, yes_bid_size, yes_ask_size,
               model_p, model_p_raw, model_source, model_age_min,
               model_p_capped, saturated, line, main_line_rank,
               player, team, proj_minutes, injury_status, event_ticker
        FROM read_parquet('{GLOB}', union_by_name=true)
        WHERE side IN ('yes','no')
    """)
    n_raw = con.execute("select count(*) from raw").fetchone()[0]
    n_translated = con.execute(
        "select count(*) from raw where lower(coalesce(model_source,'')) like '%translated%'"
    ).fetchone()[0]

    con.execute("""
        CREATE TABLE settled AS
        SELECT r.*, res.result,
               CAST(res.result = r.side AS INTEGER) AS hit,
               strftime(r.gst AT TIME ZONE 'America/New_York', '%Y-%m-%d') AS slate_et,
               (r.ask - r.bid) AS spread,
               (r.bid + r.ask) / 2.0 AS mid,
               CASE WHEN r.side='yes' THEN r.yes_bid_size ELSE r.yes_ask_size END AS bid_size,
               CASE WHEN r.side='yes' THEN r.yes_ask_size ELSE r.yes_bid_size END AS ask_size
        FROM raw r JOIN res USING(ticker)
        WHERE r.pregame
          AND r.bid > 0 AND r.ask < 1 AND r.ask > 0 AND r.ask >= r.bid
          AND r.minutes_to_tip > 0 AND r.gst IS NOT NULL
          AND lower(coalesce(r.model_source,'')) NOT LIKE '%translated%'
          AND strftime(r.gst AT TIME ZONE 'America/New_York', '%m-%d') NOT IN ('11-28','11-29')
    """)
    con.execute("DROP TABLE raw")
    n_settled = con.execute("select count(*) from settled").fetchone()[0]
    n_dates = con.execute("select count(distinct slate_et) from settled").fetchone()[0]
    cov = con.execute("select min(slate_et), max(slate_et) from settled").fetchone()
    settled_sides = con.execute("select count(distinct (ticker || '|' || side)) from settled").fetchone()[0]
    tickers = con.execute("select count(distinct ticker) from settled").fetchone()[0]

    con.execute("""
        CREATE TABLE settled2 AS
        SELECT *,
               min(ask) OVER (PARTITION BY ticker, side ORDER BY ts
                              ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS fut_min_ask,
               count(*) OVER (PARTITION BY ticker, side ORDER BY ts
                              ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS n_future,
               ts + INTERVAL 5 MINUTE AS t5,
               ts + INTERVAL 30 MINUTE AS t30,
               ts + INTERVAL 60 MINUTE AS t60
        FROM settled
    """)
    con.execute("DROP TABLE settled")
    con.execute("ALTER TABLE settled2 RENAME TO settled")

    con.execute("""
        CREATE TABLE close AS
        SELECT ticker, side, arg_max(ask, ts) AS ask_close, arg_max(bid, ts) AS bid_close,
               arg_max(mid, ts) AS mid_close, max(ts) AS ts_close
        FROM settled GROUP BY ticker, side
    """)

    parts = []
    for lo, hi, label in TARGET_BINS:
        parts.append(f"""
          SELECT * FROM (
            SELECT s.*, {label} AS horizon_min, {lo} AS bin_lo, {hi} AS bin_hi,
                   row_number() OVER (PARTITION BY s.ticker, s.side
                                      ORDER BY abs(s.minutes_to_tip - {label}), s.ts) AS rk
            FROM settled s
            WHERE s.minutes_to_tip > {lo} AND s.minutes_to_tip <= {hi}
              AND s.spread <= 0.05 AND s.n_future >= 1 AND s.fut_min_ask IS NOT NULL
          ) WHERE rk = 1
        """)
    con.execute("CREATE TABLE entries0 AS " + " UNION ALL ".join(parts))

    con.execute("""
        CREATE TABLE entries AS
        SELECT e.ticker, e.side, e.gid, e.slate_et, e.sport, e.series, e.market_type,
               e.line, e.main_line_rank, e.model_p, e.model_p_raw, e.model_source,
               e.model_age_min, e.model_p_capped, e.saturated,
               e.player, e.team, e.proj_minutes, e.injury_status, e.event_ticker,
               e.horizon_min, e.minutes_to_tip, e.ts AS ts_entry, e.gst,
               e.bid, e.ask, e.mid, e.spread, e.bid_size, e.ask_size,
               e.hit, e.fut_min_ask, e.n_future,
               m5.mid AS mid_5m, m5.ts AS ts_5m,
               m30.mid AS mid_30m, m30.ts AS ts_30m,
               m60.mid AS mid_60m, m60.ts AS ts_60m,
               c.ask_close, c.bid_close, c.mid_close, c.ts_close
        FROM entries0 e
        LEFT JOIN close c ON c.ticker = e.ticker AND c.side = e.side
        ASOF LEFT JOIN settled m5 ON m5.ticker = e.ticker AND m5.side = e.side AND m5.ts >= e.t5
        ASOF LEFT JOIN settled m30 ON m30.ticker = e.ticker AND m30.side = e.side AND m30.ts >= e.t30
        ASOF LEFT JOIN settled m60 ON m60.ticker = e.ticker AND m60.side = e.side AND m60.ts >= e.t60
    """)
    n_entries = con.execute("select count(*) from entries").fetchone()[0]
    e_cov = con.execute("select min(slate_et), max(slate_et), count(distinct slate_et) from entries").fetchone()
    con.execute("DROP TABLE entries0")

    con.execute(f"COPY (SELECT * FROM entries) TO '{WORK / 'panel_entries.parquet'}' (FORMAT PARQUET)")
    con.execute(f"""COPY (SELECT ticker, side, gid, slate_et, sport, series, market_type,
                 minutes_to_tip, ts, bid, ask, mid, spread, bid_size, ask_size,
                 model_p, model_source, hit, fut_min_ask, n_future FROM settled)
                 TO '{WORK / 'panel_settled.parquet'}' (FORMAT PARQUET)""")

    summary = dict(
        n_raw_quote_rows=int(n_raw),
        n_translated_source_rows_dropped=int(n_translated),
        results_yes_no_tickers=len(yes_no),
        results_excluded_void_scalar_tickers=len(excluded),
        n_settled_pregame_rows=int(n_settled),
        n_settled_ticker_sides=int(settled_sides),
        n_settled_tickers=int(tickers),
        n_et_slate_dates=int(n_dates),
        et_slate_range=[cov[0], cov[1]],
        n_entries_spread_le_5c_post_asof=int(n_entries),
        entries_et_dates=int(e_cov[2]),
        entries_et_range=[e_cov[0], e_cov[1]],
        f3_gate_pass=bool(n_dates >= 15 and settled_sides >= 23000),
    )
    (WORK / "build_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
