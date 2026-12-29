#!/usr/bin/env python3
"""FBQ-667 independent verification of CoS-064 guardrail (b): full multi-date
Dec-2026 F3 coverage on quote_time_log + results.jsonl (read-only).

Outputs fbq667_coverage_check.json (compact). No DB writes, no data/ recursion.
"""
from __future__ import annotations

import glob
import json
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path("/workspace/master-betting")
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
OUT = ROOT / "research" / "freebuff_runs" / "fbq667_coverage_check.json"
ET = "America/New_York"
NOV_EXCL = {"11-28", "11-29"}
SPREAD_MAX = 0.05


def main() -> None:
    res_map: dict[str, int] = {}
    counts = {"yes": 0, "no": 0, "other": 0}
    with open(RESULTS) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict) or not r.get("ticker"):
                continue
            rr = str(r.get("result", "")).lower()
            if rr in ("yes", "no"):
                counts[rr] += 1
                res_map[str(r["ticker"])] = 1 if rr == "yes" else 0
            else:
                counts["other"] += 1
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})

    files = sorted(glob.glob(QUOTE_GLOB))
    con = duckdb.connect()
    con.register("res", res_df)
    total_rows = int(con.sql(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)"
    ).fetchall()[0][0])

    meta = con.sql(f"""
        SELECT q.ticker, any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        GROUP BY q.ticker
    """).fetchdf()
    meta["date"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce").dt.tz_convert(
        ET).dt.strftime("%Y-%m-%d")
    dec_meta = meta[(meta["date"] >= "2026-12-01") & (meta["date"] <= "2026-12-31") &
                    ~meta["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)]

    valid_sides = con.sql(f"""
        SELECT q.ticker, q.side, any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
          AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
          AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
          AND q.minutes_to_tip > 5 AND q.game_start_utc IS NOT NULL
        GROUP BY q.ticker, q.side
    """).fetchdf()
    valid_sides["date"] = pd.to_datetime(valid_sides["gst"], utc=True, errors="coerce").dt.tz_convert(
        ET).dt.strftime("%Y-%m-%d")
    valid_dec = valid_sides[(valid_sides["date"] >= "2026-12-01") &
                            (valid_sides["date"] <= "2026-12-31") &
                            ~valid_sides["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)]
    con.close()

    n_dates = int(dec_meta["date"].nunique())
    n_tickers = int(valid_dec["ticker"].nunique())
    gate = bool(n_dates >= 15 and n_tickers >= 23000)

    out = {
        "quote_files": len(files),
        "quote_total_rows": total_rows,
        "results_counts": counts,
        "results_settled_total": counts["yes"] + counts["no"],
        "dec_et_dates": n_dates,
        "dec_date_min": str(dec_meta["date"].min()),
        "dec_date_max": str(dec_meta["date"].max()),
        "dec_valid_ticker_sides": int(len(valid_dec)),
        "dec_valid_unique_tickers": n_tickers,
        "gate_15dates_23k_tickers_passed": gate,
    }
    OUT.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
