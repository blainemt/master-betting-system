#!/usr/bin/env python3
"""FBQ-FS-20261229-1534-0094: build full multi-date Dec-2026 real-Kalshi F3 quote panel.

Read-only inputs:
  research/model_continuous/quote_time_log/log/*.parquet (real Kalshi pregame quotes)
  research/forward_tracker/results.jsonl (settled results)
No SQLite. No live APIs. ET slate_date from UTC game_start_utc. Cutoff ET date <= 2026-12-26.
Writes only under research/freebuff_runs/fbq_fs_20261229_1534_0094_work/.
"""
from __future__ import annotations
import json, time
from pathlib import Path
import duckdb, numpy as np, pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]  # /workspace/master-betting
OUT = HERE
CUTOFF = "2026-12-26"
RESULTS = REPO / "research" / "forward_tracker" / "results.jsonl"
LOG_GLOB = str(REPO / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
HORIZONS = [(135.0, 270.0, 180), (75.0, 135.0, 90), (45.0, 75.0, 60), (22.5, 45.0, 30), (0.0, 22.5, 15)]


def main():
    t0 = time.time()
    res = {}
    with open(RESULTS) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if isinstance(r, dict) and r.get("ticker") and r.get("result") in ("yes", "no"):
                res[r["ticker"]] = r["result"]
    rd = pd.DataFrame({"ticker": list(res.keys()), "result": list(res.values())})
    con = duckdb.connect()
    tmp = OUT / "ducktmp"
    tmp.mkdir(parents=True, exist_ok=True)
    con.execute("SET memory_limit='380MB'; SET threads=1; SET preserve_insertion_order=false;")
    con.execute(f"SET temp_directory='{tmp}'")
    con.register("res", rd)
    # Base quote rows: real Kalshi yes/no asks & bids, pregame, tight spread <=5c, settled, <= cutoff.
    con.execute(f"""
    CREATE TEMP TABLE base AS
    SELECT t.ticker, t.side, t.series, t.market_type, t.sport, t.game_key AS gid,
           t.event_ticker, t.kalshi_title, t.yes_sub_title, t.player, t.team, t.line,
           t.strike_type, t.snapshot_ts_utc, t.game_start_utc, t.minutes_to_tip,
           t.bid, t.ask, (t.ask - t.bid) AS spread, t.yes_bid, t.yes_ask, t.no_bid, t.no_ask,
           t.yes_bid_size, t.yes_ask_size, t.volume, t.open_interest, t.model_p,
           timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date,
           r.result
    FROM read_parquet('{LOG_GLOB}', union_by_name=true) t
    JOIN res r USING(ticker)
    WHERE t.pregame AND t.ask_valid AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
      AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= 0.05
      AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
      AND t.side IN ('yes','no')
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE <= DATE '{CUTOFF}'
    """)
    nraw = con.execute("SELECT COUNT(*) FROM base").fetchone()[0]
    ndup = con.execute("""SELECT COUNT(*) FROM (
        SELECT ticker, side, snapshot_ts_utc, COUNT(*) c FROM base
        GROUP BY 1,2,3 HAVING c > 1)""").fetchone()[0]
    # Dedup (keep one row per ticker/side/snapshot) if duplicates exist.
    con.execute("""
    CREATE TEMP TABLE b AS
    SELECT * EXCLUDE(rn) FROM (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side, snapshot_ts_utc
        ORDER BY snapshot_ts_utc) AS rn FROM base)
    WHERE rn = 1
    """)
    con.execute("DROP TABLE base")
    # Time-order features within (ticker, side)
    con.execute("""
    CREATE TEMP TABLE q AS
    SELECT *,
      ROW_NUMBER() OVER w AS quote_seq_pos,
      COUNT(*) OVER (PARTITION BY ticker, side) AS n_snaps,
      LAG(ask) OVER w AS prev_ask,
      LAG(bid) OVER w AS prev_bid,
      LAG(spread) OVER w AS prev_spread,
      LAG(volume) OVER w AS prev_volume,
      LAG(yes_bid_size) OVER w AS prev_yes_bid_size,
      LAG(yes_ask_size) OVER w AS prev_yes_ask_size,
      FIRST_VALUE(spread) OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS first_spread,
      MIN(ask) OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc
        ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS future_min_ask
    FROM b
    WINDOW w AS (PARTITION BY ticker, side ORDER BY snapshot_ts_utc)
    """)
    con.execute("DROP TABLE b")
    # Coverage
    cov = con.execute("""
      SELECT slate_date, sport, COUNT(*) n_quote_rows, COUNT(DISTINCT ticker) n_tickers,
             COUNT(DISTINCT ticker || '|' || side) n_legs, COUNT(DISTINCT gid) n_games
      FROM q GROUP BY 1,2 ORDER BY 1,2
    """).fetchdf()
    cov.to_csv(OUT / "full_f3_coverage_by_date_sport.csv", index=False)
    # Horizon entries (nearest snapshot to target mtt, future snapshot must exist)
    parts = []
    for lo, hi, label in HORIZONS:
        d = con.execute(f"""
        WITH x AS (
          SELECT *, ABS(minutes_to_tip - {float(label)}) AS dist_to_target,
                 ROW_NUMBER() OVER (PARTITION BY ticker, side
                   ORDER BY ABS(minutes_to_tip - {float(label)}), snapshot_ts_utc) AS rn
          FROM q
          WHERE minutes_to_tip > {float(lo)} AND minutes_to_tip <= {float(hi)}
            AND future_min_ask IS NOT NULL
        )
        SELECT * EXCLUDE(rn, dist_to_target), {label} AS horizon FROM x WHERE rn = 1
        """).fetchdf()
        parts.append(d)
        print("horizon", label, "entries", len(d), flush=True)
    ep = pd.concat(parts, ignore_index=True)
    ep["hit"] = (ep["result"] == ep["side"]).astype(int)
    ep["slate_date"] = ep["slate_date"].astype(str)
    for c in ["ask", "bid", "spread", "future_min_ask", "line", "minutes_to_tip", "model_p",
              "yes_bid", "yes_ask", "no_bid", "no_ask", "yes_bid_size", "yes_ask_size",
              "volume", "open_interest", "prev_ask", "prev_bid", "prev_spread", "prev_volume",
              "first_spread"]:
        ep[c] = pd.to_numeric(ep[c], errors="coerce")
    ep["gid"] = ep["gid"].astype(str)
    ep["side"] = ep["side"].astype(str)
    ep["sport"] = ep["sport"].astype(str)
    ep["series"] = ep["series"].astype(str)
    ep["ticker"] = ep["ticker"].astype(str)
    ep["rung_group"] = ep["ticker"].str.rsplit("-", n=1).str[0]
    # adverse-selection crossing and passive limits (same conventions as maker_fill_simulator)
    fma = ep["future_min_ask"].to_numpy(float)
    ep["ask_crosses_bid_pretip"] = (fma <= ep["bid"].to_numpy(float) + 1e-9).astype(int)
    ep["L_bid"] = ep["bid"].to_numpy(float)
    ep["L_1c"] = np.minimum(ep["bid"].to_numpy(float) + 0.01, ep["ask"].to_numpy(float) - 0.01)
    mid = np.floor(((ep["bid"].to_numpy(float) + ep["ask"].to_numpy(float)) / 2.0) * 100.0 + 1e-9) / 100.0
    ep["L_mid"] = np.minimum(np.maximum(mid, ep["bid"].to_numpy(float)), ep["ask"].to_numpy(float) - 0.01)
    for lim, col in [("bid", "L_bid"), ("1c", "L_1c"), ("mid", "L_mid")]:
        ep["fill_" + lim] = (fma <= ep[col].to_numpy(float) + 1e-9).astype(int)
    # Snapshot-change features
    ep["ask_chg"] = ep["ask"] - ep["prev_ask"]
    ep["spread_chg"] = ep["spread"] - ep["prev_spread"]
    ep["spread_compression"] = ep["first_spread"] - ep["spread"]
    ep["depth_imb"] = (ep["yes_bid_size"] - ep["yes_ask_size"]) / (
        ep["yes_bid_size"] + ep["yes_ask_size"]).replace(0, np.nan)
    ep["quote_age_min"] = ep["prev_volume"]  # kept for schema stability
    ep.to_parquet(OUT / "full_f3_entries.parquet", index=False)
    summary = {
        "study_id": "FBQ-FS-20261229-1534-0094",
        "source": "quote_time_log + forward_tracker/results.jsonl (real Kalshi quotes)",
        "cutoff": CUTOFF,
        "n_results_tickers": int(len(rd)),
        "n_raw_quote_rows": int(nraw),
        "n_dup_keys": int(ndup),
        "n_quote_rows_kept": int(con.execute("SELECT COUNT(*) FROM q").fetchone()[0]),
        "n_dates": int(cov["slate_date"].astype(str).nunique()),
        "dates": sorted([str(x) for x in cov["slate_date"].unique().tolist()]),
        "n_legs_unique_sum_across_dates": int(cov.groupby("slate_date")["n_legs"].sum().sum()),
        "sports": {k: int(v) for k, v in cov.groupby("sport")["n_legs"].sum().items()},
        "n_entries": int(len(ep)),
        "entries_by_horizon": {str(k): int(v) for k, v in ep["horizon"].value_counts().sort_index().items()},
        "entries_by_sport": {str(k): int(v) for k, v in ep["sport"].value_counts().items()},
        "entry_dates_by_horizon": {str(h): int(g["slate_date"].nunique()) for h, g in ep.groupby("horizon")},
        "entry_hit_rate": float(ep["hit"].mean()),
        "entry_ask_mean": float(ep["ask"].mean()),
        "fill_rate_bid_by_horizon": {str(h): float(g["fill_bid"].mean()) for h, g in ep.groupby("horizon")},
        "fill_rate_1c_by_horizon": {str(h): float(g["fill_1c"].mean()) for h, g in ep.groupby("horizon")},
        "elapsed_s": round(time.time() - t0, 1),
    }
    with open(OUT / "full_f3_panel_summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
