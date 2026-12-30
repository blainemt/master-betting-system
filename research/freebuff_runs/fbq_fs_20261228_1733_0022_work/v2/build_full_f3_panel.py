#!/usr/bin/env python3
"""Build full multi-date Dec-2026 real-Kalshi quote entry panel (CoS-064 guardrail 2).

Read-only inputs:
  research/model_continuous/quote_time_log/log/*.parquet  (real Kalshi pregame quotes)
  research/forward_tracker/results.jsonl                  (settled results)
No SQLite, no data/*.db, no live APIs. ET slate_date from UTC game_start_utc.
Cutoff: ET slate_date <= 2026-12-26. Writes only under research/freebuff_runs/.
"""
from __future__ import annotations
import json, time
from pathlib import Path
import duckdb, numpy as np, pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
ROOT = REPO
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
            try: r = json.loads(line)
            except Exception: continue
            if isinstance(r, dict) and r.get("ticker") and r.get("result") in ("yes", "no"):
                res[r["ticker"]] = r["result"]
    rd = pd.DataFrame({"ticker": list(res.keys()), "result": list(res.values())})
    con = duckdb.connect()
    con.execute("SET memory_limit='1.5GB'; SET threads=2; SET preserve_insertion_order=false;")
    con.register("res", rd)
    base = f"""
    SELECT t.ticker, t.side, t.series, t.sport, t.game_key AS gid, t.event_ticker,
           t.snapshot_ts_utc, t.game_start_utc, t.minutes_to_tip, t.bid, t.ask,
           (t.ask - t.bid) AS spread, t.volume, t.line, t.yes_sub_title, t.model_p,
           t.kalshi_title,
           timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date,
           r.result,
           MIN(t.ask) OVER (PARTITION BY t.ticker, t.side ORDER BY t.snapshot_ts_utc
                            ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS future_min_ask
    FROM read_parquet('{LOG_GLOB}') t
    JOIN res r USING(ticker)
    WHERE t.pregame AND t.ask_valid AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
      AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= 0.05
      AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
      AND t.side IN ('yes','no')
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE <= DATE '{CUTOFF}'
    """
    cov = con.execute(f"""
      SELECT slate_date, sport, COUNT(*) n_quote_rows,
             COUNT(DISTINCT ticker) n_tickers,
             COUNT(DISTINCT ticker || '|' || side) n_legs,
             COUNT(DISTINCT gid) n_games
      FROM ({base}) GROUP BY 1,2 ORDER BY 1,2
    """).fetchdf()
    cov.to_csv(OUT / "full_f3_coverage_by_date_sport.csv", index=False)
    parts = []
    for lo, hi, label in HORIZONS:
        q = f"""
        WITH b AS ({base}),
        x AS (
          SELECT *, ABS(minutes_to_tip - {float(label)}) AS dist,
                 ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY ABS(minutes_to_tip - {float(label)}), snapshot_ts_utc) AS rn
          FROM b
          WHERE minutes_to_tip > {float(lo)} AND minutes_to_tip <= {float(hi)}
            AND future_min_ask IS NOT NULL
        )
        SELECT * EXCLUDE(rn, dist), {label} AS horizon
        FROM x WHERE rn = 1
        """
        d = con.execute(q).fetchdf()
        parts.append(d)
        print("horizon", label, "entries", len(d), "legs", d.groupby(["ticker","side"]).ngroups if len(d) else 0)
    ep = pd.concat(parts, ignore_index=True)
    ep["hit"] = (ep["result"] == ep["side"]).astype(int)
    ep["ask"] = pd.to_numeric(ep["ask"], errors="coerce")
    ep["bid"] = pd.to_numeric(ep["bid"], errors="coerce")
    ep["spread"] = pd.to_numeric(ep["spread"], errors="coerce")
    ep["future_min_ask"] = pd.to_numeric(ep["future_min_ask"], errors="coerce")
    ep["line"] = pd.to_numeric(ep["line"], errors="coerce")
    ep["slate_date"] = ep["slate_date"].astype(str)
    ep["gid"] = ep["gid"].astype(str)
    ep["side"] = ep["side"].astype(str)
    ep["sport"] = ep["sport"].astype(str)
    ep["series"] = ep["series"].astype(str)
    ep["ticker"] = ep["ticker"].astype(str)
    ep["ask_crosses_bid_pretip"] = (ep["future_min_ask"] <= ep["bid"] + 1e-9).astype(int)
    # passive limits (same as maker_fill_simulator.passive_limit)
    ep["L_bid"] = ep["bid"]
    ep["L_1c"] = np.minimum(ep["bid"] + 0.01, ep["ask"] - 0.01)
    ep["L_mid"] = np.minimum(np.maximum(np.floor((ep["bid"] + ep["ask"]) / 2.0 * 100.0 + 1e-9) / 100.0, ep["bid"]), ep["ask"] - 0.01)
    for lim, col in [("bid", "L_bid"), ("1c", "L_1c"), ("mid", "L_mid")]:
        ep["fill_" + lim] = (ep["future_min_ask"] <= ep[col] + 1e-9).astype(int)
    # ticker rung group (strip trailing line suffix)
    ep["rung_group"] = ep["ticker"].str.rsplit("-", n=1).str[0]
    ep.to_parquet(OUT / "full_f3_entries.parquet", index=False)
    summary = {
        "study_id": "FBQ-FS-20261228-1733-0022",
        "source": "quote_time_log + forward_tracker/results.jsonl (real Kalshi quotes)",
        "cutoff": CUTOFF,
        "n_quote_rows": int(cov["n_quote_rows"].sum()),
        "n_dates": int(cov["slate_date"].nunique()),
        "dates": sorted(cov["slate_date"].unique().tolist()),
        "n_legs_unique": int(cov.groupby("slate_date")["n_legs"].sum()),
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
