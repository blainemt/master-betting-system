#!/usr/bin/env python3
"""FBQ-791 local lightweight prep: Dec-2026 F3 Kalshi panel (quote_time_log + results.jsonl)."""
import glob, json, math
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs/fbq791_work"
QDIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"

SERIES = {
    "KXNBATOTAL": ("NBA", "total"),
    "KXNBAPTS": ("NBA", "pts"),
    "KXNBAREB": ("NBA", "reb"),
    "KXNBAAST": ("NBA", "ast"),
    "KXNBA3PT": ("NBA", "tpm"),
    "KXNCAAMBTOTAL": ("NCAAB", "total"),
    "KXNHLPTS": ("NHL", "player_points"),
}
ALL_SERIES_FOR_COV = None  # all series in quote log

def fee_ceil(p, rate=0.07):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def main():
    res = {}
    with open(RESULTS, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            tick = str(o.get("ticker", ""))
            r = str(o.get("result", "")).lower()
            if tick and o.get("status") == "finalized" and r in ("yes", "no"):
                res[tick] = int(r == "yes")
    print("finalized results tickers:", len(res))
    con = duckdb.connect()
    files = sorted(glob.glob(str(QDIR / "*.parquet")))
    farr = "[" + ",".join("'" + p + "'" for p in files) + "]"
    con.register("res", pd.DataFrame({"ticker": list(res), "y": list(res.values())}))
    # global F3 coverage audit: quote log rows joined to results finalized, Dec-2026 ET dates
    cov = con.execute(f"""
      WITH q AS (
        SELECT ticker, series, sport, side, game_key,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date
        FROM read_parquet({farr}, union_by_name=true)
        WHERE pregame AND ask_valid AND minutes_to_tip > 0 AND game_start_utc IS NOT NULL
      ), j AS (
        SELECT q.* FROM q JOIN res USING(ticker)
      )
      SELECT count(*) legs, count(DISTINCT ticker) tickers,
             count(DISTINCT game_key) games, count(DISTINCT slate_date) et_dates,
             min(slate_date) mn, max(slate_date) mx
      FROM j
      WHERE slate_date BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        AND substr(CAST(slate_date AS VARCHAR),6,5) NOT IN ('11-28','11-29')
    """).df()
    print("global F3 coverage:", cov.to_dict("records"))

    series_sql = ",".join("'" + s + "'" for s in SERIES)
    # latest pregame snapshot per ticker+side (latest = smallest minutes_to_tip > 0, tie latest snapshot)
    q = f"""
      WITH q AS (
        SELECT ticker, series, sport, game_key, game_id, side, bid, ask, line, minutes_to_tip,
               snapshot_ts_utc, team, player, injury_status, market_type,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date,
               CAST(game_start_utc AS TIMESTAMPTZ) game_start_ts
        FROM read_parquet({farr}, union_by_name=true)
        WHERE series IN ({series_sql}) AND pregame AND ask_valid
          AND minutes_to_tip > 0 AND minutes_to_tip <= 240 AND game_start_utc IS NOT NULL
      ), ranked AS (
        SELECT *, row_number() OVER (PARTITION BY ticker, side
                 ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
        FROM q
      )
      SELECT * EXCLUDE(rn) FROM ranked WHERE rn = 1
    """
    quotes = con.execute(q).df()
    quotes["ticker"] = quotes.ticker.astype(str)
    print("latest quotes rows:", len(quotes), "tickers:", quotes.ticker.nunique())
    yes = quotes[quotes.side.astype(str).str.lower().eq("yes")].rename(columns={"bid": "yb", "ask": "ya", "snapshot_ts_utc": "snap_yes"}).copy()
    no = quotes[quotes.side.astype(str).str.lower().eq("no")][["ticker", "bid", "ask", "snapshot_ts_utc"]].rename(columns={"bid": "nb", "ask": "na", "snapshot_ts_utc": "snap_no"})
    d = yes.merge(no, on="ticker", how="inner")
    d = d.merge(pd.DataFrame({"ticker": list(res), "y": list(res.values())}), on="ticker", how="left")
    for c in ["yb", "ya", "nb", "na", "line", "minutes_to_tip"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    # KXNBATOTAL is not in results.jsonl: settle from box_all actual totals (authoritative box score)
    raw_g = pd.read_parquet(OUT / "nba_games_raw.parquet")[["gid", "actual_total"]]
    raw_g["gid"] = raw_g.gid.astype(str)
    d["gid_clean"] = d.game_id.astype(str).str.replace(r"\.0$", "", regex=True)
    d = d.merge(raw_g, left_on="gid_clean", right_on="gid", how="left", suffixes=("", "_g"))
    need_box = d.series.eq("KXNBATOTAL") & d.y.isna() & d.actual_total.notna() & d.line.notna()
    d.loc[need_box, "y"] = (d.loc[need_box, "actual_total"] > d.loc[need_box, "line"]).astype(float)
    d = d[d.y.isin([0.0, 1.0])].copy()
    d["spr_yes"] = d.ya - d.yb
    d["spr_no"] = d.na - d.nb
    d["same_snap"] = d.snap_yes.astype(str).eq(d.snap_no.astype(str))
    print("paired rows before spread filter:", len(d), "same snap frac:", float(d.same_snap.mean()))
    d = d[(d.ya > 0) & (d.ya < 1) & (d.na > 0) & (d.na < 1) & (d.yb >= 0) & (d.nb >= 0) &
          (d.spr_yes >= 0) & (d.spr_yes <= 0.05 + 1e-9) &
          (d.spr_no >= 0) & (d.spr_no <= 0.05 + 1e-9)].copy()
    d["date"] = pd.to_datetime(d.slate_date).dt.strftime("%Y-%m-%d")
    d = d[(d.date >= "2026-12-01") & (d.date <= "2026-12-31") &
          ~d.date.str[5:].isin(["11-28", "11-29"])].copy()
    d["sport"] = d.series.map(lambda s: SERIES[s][0])
    d["market"] = d.series.map(lambda s: SERIES[s][1])
    d["gid"] = d.game_id.astype(str).str.replace(r"\.0$", "", regex=True)
    d["game_key"] = d.game_key.astype(str)
    d["p_market"] = ((d.yb + d.ya) / 2.0 + 1.0 - (d.nb + d.na) / 2.0) / 2.0
    d["mid_yes"] = (d.yb + d.ya) / 2.0
    d["market_width"] = ((d.spr_yes + d.spr_no) / 2.0).clip(lower=0)
    d["spread_proxy"] = np.maximum(d.spr_yes, d.spr_no).clip(lower=0)
    d["yes_ask"] = d.ya
    d["no_ask"] = d.na
    d["yes_bid"] = d.yb
    d["no_bid"] = d.nb
    d["fee_ceil"] = fee_ceil(d.p_market)
    d["y"] = d.y.astype(float)
    d["season"] = "2026-27"
    d["decision_ts_utc"] = d.snap_yes
    d["team"] = d.team.astype(str).replace({"None": "", "nan": ""})
    d["player"] = d.player.astype(str).replace({"None": "", "nan": ""})
    d["injury_status"] = d.injury_status.astype(str).replace({"None": "", "nan": ""})
    print("F3 panel rows:", len(d), "tickers:", d.ticker.nunique(), "dates:", d.date.nunique(),
          "dates range:", d.date.min(), d.date.max())
    print("by series:", d.groupby(["sport", "series", "market"]).agg(rows=("ticker", "size"), dates=("date", "nunique"), gids=("gid", "nunique")).to_dict("index"))
    print("minutes_to_tip quantiles:", d.minutes_to_tip.quantile([0, .25, .5, .75, 1]).to_dict())
    keep = ["ticker", "series", "sport", "market", "gid", "game_key", "date", "slate_date",
            "line", "p_market", "mid_yes", "yes_ask", "no_ask", "yes_bid", "no_bid",
            "yb", "ya", "nb", "na", "y", "minutes_to_tip", "decision_ts_utc", "game_start_ts",
            "team", "player", "injury_status", "market_width", "spread_proxy", "fee_ceil"]
    d[keep].to_parquet(OUT / "f3_panel_raw.parquet", index=False)
    cov_out = cov.to_dict("records")[0]
    with open(OUT / "f3_coverage_audit.json", "w") as fh:
        json.dump({"global_dec2026": cov_out, "panel_rows": int(len(d)), "panel_dates": int(d.date.nunique()),
                   "panel_tickers": int(d.ticker.nunique())}, fh, indent=1, default=str)

    # per-game market-implied main total line from KXNBATOTAL / KXNCAAMBTOTAL strikes
    tq = con.execute(f"""
      WITH q AS (
        SELECT series, game_id, line, side, bid, ask, minutes_to_tip, snapshot_ts_utc
        FROM read_parquet({farr}, union_by_name=true)
        WHERE series IN ('KXNBATOTAL','KXNCAAMBTOTAL') AND pregame AND ask_valid
          AND minutes_to_tip > 0 AND minutes_to_tip <= 240 AND side='yes' AND line IS NOT NULL
      ), r AS (
        SELECT *, row_number() OVER (PARTITION BY series, game_id, line
                 ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
        FROM q
      )
      SELECT series, CAST(game_id AS VARCHAR) gid, CAST(line AS DOUBLE) line,
             (bid + ask) / 2.0 AS mid, minutes_to_tip, snapshot_ts_utc
      FROM r WHERE rn = 1
    """).df()
    con.close()
    tq["mid"] = pd.to_numeric(tq.mid, errors="coerce")
    tq["line"] = pd.to_numeric(tq.line, errors="coerce")
    tq["dist"] = (tq.mid - 0.5).abs()
    mainline = tq.sort_values(["series", "gid", "dist"]).groupby(["series", "gid"], as_index=False).first()
    mainline["sport"] = mainline.series.map(lambda s: "NBA" if s == "KXNBATOTAL" else "NCAAB")
    mainline[["sport", "gid", "line", "mid", "minutes_to_tip", "snapshot_ts_utc"]].to_parquet(OUT / "f3_main_total_lines.parquet", index=False)
    print("main total lines:", len(mainline), mainline.groupby("sport").size().to_dict())

if __name__ == "__main__":
    main()
