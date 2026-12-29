#!/usr/bin/env python3
"""SLQ-057 stage 1: data assembly (read-only).
- NCAAB historical (F1/F2): games.parquet + closing_lines.parquet totals + 1H scores.
- F3 forward: Kalshi total quotes from quote_time_log (duckdb read of parquet glob)
  + outcomes from research/forward_tracker/results.jsonl.
ET slate dates only (America/New_York); Nov 28-29 excluded.
Writes research/freebuff_runs/slq057_stage1.json (small).
"""
import json
import duckdb
import pandas as pd
import numpy as np

REPO = "/workspace/master-betting"
ET = "America/New_York"

def utc_to_et(s):
    t = pd.Timestamp(s)
    if t.tzinfo is None:
        t = t.tz_localize("UTC")
    return t.tz_convert(ET).strftime("%Y-%m-%d")

def main():
    # ---- NCAAB historical ----
    g = pd.read_parquet(f"{REPO}/data/cbb/games.parquet")
    c = pd.read_parquet(f"{REPO}/data/cbb/closing_lines.parquet")
    # NCAAB: identify via schedule? use games that have a total in closing and season in 2024-2027
    cg = c.groupby("game_id", as_index=False).first()
    tot = cg[["game_id", "total"]].copy()
    gg = g.merge(tot, on="game_id", how="inner")
    gg = gg[gg["total"].notna()]
    # NCAAB identification: season in {2024,2025,2026,2027} and box_valid
    gg = gg[gg["season"].isin([2024, 2025, 2026, 2027])]
    gg["final_total"] = gg["home_score"] + gg["away_score"]
    gg["h1_total"] = gg["home_h1"] + gg["away_h1"]
    gg["y_over"] = (gg["final_total"] > gg["total"]).astype(int)
    gg["et_date"] = gg["start_utc"].map(utc_to_et)
    season = gg["season"]
    sg = season.map({2024: "2024-25", 2025: "2024-25", 2026: "2025-26", 2027: "2025-26"})
    gg["season_label"] = sg
    hist = gg[["gid" if "gid" in gg else "game_id", "season", "total", "h1_total", "y_over", "et_date", "final_total"]].rename(columns={"game_id": "gid"}).copy()
    print("hist rows", len(hist))
    print(hist.groupby("season").agg(n=("gid", "size"), d=("et_date", "nunique")))

    # ---- F3 total quotes ----
    con = duckdb.connect()
    con.execute("CREATE VIEW q AS SELECT * FROM read_parquet('%s')" % (f"{REPO}/research/model_continuous/quote_time_log/log/snap_*.parquet"))
    qt = con.execute("""
        SELECT ticker, side, bid, ask, line, kalshi_title, snapshot_ts_utc, game_id,
               game_start_utc, game_date_pt, minutes_to_tip
        FROM q WHERE series IN ('KXNCAAMBTOTAL','KXNBATOTAL')
    """).df()
    # per ticker: earliest snapshot = pregame ask; latest = live
    qt["snap"] = pd.to_datetime(qt["snapshot_ts_utc"])
    qt = qt.sort_values("snap")
    pre = qt.groupby("ticker", as_index=False).first()
    live = qt.sort_values("snap").groupby("ticker", as_index=False).last()
    # results
    res = {}
    with open(f"{REPO}/research/forward_tracker/results.jsonl") as fh:
        for line in fh:
            o = json.loads(line)
            res[o["ticker"]] = o
    pre = pre[pre["ticker"].isin(res)]
    live = live[live["ticker"].isin(res)]
    print("f3 total quote tickers pre", len(pre), "live", len(live))
    # join outcomes: for total market, side yes -> result yes?
    r = pre.copy()
    r["result"] = r["ticker"].map(lambda t: res[t]["result"] if t in res else None)
    print(r["result"].value_counts(dropna=False))
    # spread stats on 'yes' side: ask-bid
    s = live[live["side"] == "yes"][["ticker", "bid", "ask"]].copy()
    s["spread"] = s["ask"] - s["bid"]
    print("live yes spread: median", s["spread"].median(), "mean", s["spread"].mean(), "n", len(s))
    sp_pre = pre[pre["side"] == "yes"][["ticker", "bid", "ask"]].copy()
    sp_pre["spread"] = sp_pre["ask"] - sp_pre["bid"]
    print("pregame yes spread: median", sp_pre["spread"].median(), "mean", sp_pre["spread"].mean(), "n", len(sp_pre))
    # ET dates of game_date_pt / game_start
    f3 = pre[["ticker", "game_id", "game_date_pt", "line"]].copy()
    f3["et_date"] = f3["game_date_pt"].map(lambda x: utc_to_et(x + "T00:00:00Z") if "T" not in x else utc_to_et(x))
    print("f3 et dates", sorted(f3["et_date"].unique()))
    out = dict(hist_n=len(hist), f3_n=len(pre), f3_live_n=len(live),
               hist_seasons=hist["season"].value_counts().to_dict(),
               f3_et_dates=sorted(f3["et_date"].unique()))
    with open(f"{REPO}/research/freebuff_runs/slq057_stage1.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))

if __name__ == "__main__":
    main()
