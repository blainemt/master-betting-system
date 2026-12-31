#!/usr/bin/env python3
"""FBQ-1001: build synchronized Kalshi-vs-book as-of-entry panel, outcomes, close mids, features."""
import duckdb, pandas as pd, numpy as np, json
from pathlib import Path
from scipy.stats import norm

ROOT = Path("/workspace/master-betting")
W = ROOT / "research/freebuff_runs/fbq1001_work"
con = duckdb.connect()
con.execute("SET threads=2; SET memory_limit='2GB'")
QTL = "research/model_continuous/quote_time_log/log/*.parquet"
MAP = "research/freebuff_runs/fbq988_work/kalshi_book_event_map_strict.parquet"

# sigmas (pre-2026-07 hist games, FBQ-988 rule)
sig = {(r.league, r.market): float(r.sd) for r in con.execute("""
SELECT league, market, stddev(CASE WHEN market='spread' THEN home_margin + line ELSE actual_total - line END) sd
FROM read_parquet('research/freebuff_runs/fbq_fs_20261229_1455_0086_work/inputs/hist_games.parquet')
WHERE date_et < '2026-07-01' AND market IN ('spread','total') AND line IS NOT NULL GROUP BY 1,2
""").fetchdf().itertuples()}
print("sigmas", {f"{k[0]}_{k[1]}": round(v,4) for k,v in sig.items()})

# 1. entry rows at E = game start - 60 min (only quotes/snapshots <= E)
ent = con.execute(f"""
WITH quotes AS (
  SELECT sport, event_ticker, game_key, ticker, market_type, line, side,
         bid, ask, yes_sub_title, volume, open_interest,
         CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS snap_ts,
         CAST(game_start_utc AS TIMESTAMPTZ) AS start_ts
  FROM read_parquet('{QTL}')
  WHERE pregame AND ask_valid AND bid IS NOT NULL AND ask IS NOT NULL
    AND side IN ('yes','no') AND market_type IN ('moneyline','spread','total')
    AND snapshot_ts_utc IS NOT NULL AND game_start_utc IS NOT NULL
),
m AS (SELECT event_ticker, book_eid, book_away, book_home, code_away, code_home FROM read_parquet('{MAP}')),
entry AS (SELECT q.*, (q.start_ts - INTERVAL 60 MINUTE) AS entry_ts FROM quotes q JOIN m USING(event_ticker)),
ranked AS (
  SELECT e.*, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY snap_ts DESC) rn
  FROM entry e WHERE snap_ts <= entry_ts
)
SELECT q.*, m.book_eid, m.book_away, m.book_home, m.code_away, m.code_home,
       timezone('America/New_York', q.start_ts)::DATE AS et_date,
       (epoch(q.entry_ts) - epoch(q.snap_ts))/60.0 AS k_age_min
FROM ranked q JOIN m USING(event_ticker)
WHERE rn = 1
""").fetchdf()
ent["et_date"] = ent["et_date"].astype(str)
print("entry rows", len(ent), "tickers", ent.ticker.nunique(), "dates", ent.et_date.nunique())

def team_for(r):
    suf = r["ticker"].split("-")[-1]
    if r["market_type"] == "moneyline":
        if suf == r["code_home"]: return r["book_home"]
        if suf == r["code_away"]: return r["book_away"]
        return None
    if r["market_type"] == "spread":
        if r["code_home"] and suf.startswith(r["code_home"]): return r["book_home"]
        if r["code_away"] and suf.startswith(r["code_away"]): return r["book_away"]
        return None
    return None
ent["team"] = ent.apply(team_for, axis=1)
con.register("ent_df", ent)

# 2. book as-of-entry joins
h2 = con.execute("""
SELECT e.sport, e.ticker, e.side, e.event_ticker, e.et_date, e.market_type, e.line, e.ask, e.bid,
       e.k_age_min, e.start_ts, e.entry_ts, e.snap_ts, e.team, e.book_eid, e.book_home, e.book_away,
       e.game_key, e.volume, e.open_interest, e.code_home, e.code_away,
       b.snapshot_ts AS book_snapshot_ts, b.fair AS book_fair_team, b.n_books, b.overround, b.commence_time
FROM ent_df e
ASOF JOIN (
  SELECT event_id, CAST(snapshot_ts AS TIMESTAMPTZ) AS snapshot_ts, outcome, fair, n_books, overround, commence_time
  FROM read_parquet('research/freebuff_runs/fbq988_work/book_game_main_h2h.parquet')
) b ON e.book_eid = b.event_id AND e.team = b.outcome AND e.entry_ts >= b.snapshot_ts
WHERE e.market_type = 'moneyline' AND e.team IS NOT NULL
""").fetchdf()
sp = con.execute("""
SELECT e.sport, e.ticker, e.side, e.event_ticker, e.et_date, e.market_type, e.line, e.ask, e.bid,
       e.k_age_min, e.start_ts, e.entry_ts, e.snap_ts, e.team, e.book_eid, e.book_home, e.book_away,
       e.game_key, e.volume, e.open_interest, e.code_home, e.code_away,
       b.snapshot_ts AS book_snapshot_ts, b.fair AS book_fair_team, b.point AS book_point,
       b.n_books, b.overround, b.commence_time
FROM ent_df e
ASOF JOIN (
  SELECT event_id, CAST(snapshot_ts AS TIMESTAMPTZ) AS snapshot_ts, outcome, point, fair, n_books, overround, commence_time
  FROM read_parquet('research/freebuff_runs/fbq988_work/book_game_main_spread.parquet')
) b ON e.book_eid = b.event_id AND e.team = b.outcome AND e.entry_ts >= b.snapshot_ts
WHERE e.market_type = 'spread' AND e.team IS NOT NULL
""").fetchdf()
tot = con.execute("""
SELECT e.sport, e.ticker, e.side, e.event_ticker, e.et_date, e.market_type, e.line, e.ask, e.bid,
       e.k_age_min, e.start_ts, e.entry_ts, e.snap_ts, e.team, e.book_eid, e.book_home, e.book_away,
       e.game_key, e.volume, e.open_interest, e.code_home, e.code_away,
       b.snapshot_ts AS book_snapshot_ts, b.main_fair, b.main_point, b.main_n_books AS n_books,
       b.overround, b.commence_time
FROM ent_df e
ASOF JOIN (
  SELECT event_id, CAST(snapshot_ts AS TIMESTAMPTZ) AS snapshot_ts, main_point, main_fair, main_n_books, overround, commence_time
  FROM read_parquet('research/freebuff_runs/fbq988_work/book_game_main_total.parquet')
) b ON e.book_eid = b.event_id AND e.entry_ts >= b.snapshot_ts
WHERE e.market_type = 'total'
""").fetchdf()
print("book matched h2h/spread/total", len(h2), len(sp), len(tot))

parts = []
for d, kind in [(h2,"h2h"),(sp,"spread"),(tot,"total")]:
    d = d.copy()
    if kind == "h2h":
        p_yes = d["book_fair_team"].to_numpy(float)
    elif kind == "spread":
        s = np.array([sig.get((l.upper(),"spread"), np.nan) for l in d.sport])
        mu = s * norm.ppf(np.clip(d["book_fair_team"].to_numpy(float), 1e-4, 1-1e-4))
        p_yes = norm.sf((d["line"].to_numpy(float) + d["book_point"].to_numpy(float) - mu)/s)
        d["offset_std"] = (d["line"].to_numpy(float) + d["book_point"].to_numpy(float))/s
    else:
        s = np.array([sig.get((l.upper(),"total"), np.nan) for l in d.sport])
        mu = s * norm.ppf(np.clip(d["main_fair"].to_numpy(float), 1e-4, 1-1e-4))
        p_yes = norm.sf((d["line"].to_numpy(float) - d["main_point"].to_numpy(float) - mu)/s)
        d["offset_std"] = (d["line"].to_numpy(float) - d["main_point"].to_numpy(float))/s
    if kind == "h2h":
        d["offset_std"] = 0.0
    d["p_yes"] = p_yes
    d["fair_sel"] = np.where(d.side == "yes", p_yes, 1-p_yes)
    d["div"] = d["fair_sel"] - d["ask"]
    d["spread_ks"] = d["ask"] - d["bid"]
    d["entry_mid"] = (d["ask"] + d["bid"])/2.0
    d["market"] = kind
    keep = ["sport","ticker","side","event_ticker","et_date","market","line","ask","bid","spread_ks",
            "entry_mid","fair_sel","div","k_age_min","n_books","overround","book_eid","book_home","book_away",
            "team","code_home","code_away","volume","open_interest","offset_std","start_ts","entry_ts","book_snapshot_ts","commence_time"]
    d = d[keep].copy()
    d["book_age_min"] = (d["entry_ts"] - pd.to_datetime(d["book_snapshot_ts"], utc=True)).dt.total_seconds()/60.0
    parts.append(d)
panel = pd.concat(parts, ignore_index=True)
for c in ["ask","bid","spread_ks","entry_mid","fair_sel","div","k_age_min","book_age_min","n_books","overround","offset_std","volume","open_interest","line"]:
    panel[c] = pd.to_numeric(panel[c], errors="coerce")
panel["book_snapshot_ts"] = pd.to_datetime(panel["book_snapshot_ts"], utc=True)
panel["start_ts"] = pd.to_datetime(panel["start_ts"], utc=True)
panel["entry_ts"] = pd.to_datetime(panel["entry_ts"], utc=True)
panel["max_age_min"] = panel[["k_age_min","book_age_min"]].max(axis=1)
panel["age_asym_min"] = panel["book_age_min"] - panel["k_age_min"]

# 3. outcomes for NBA/NHL/NFL from batch19 score tables with code aliases
ev_scores = con.execute(f"""
WITH m AS (
  SELECT DISTINCT event_ticker, sport, (timezone('America/New_York', start::TIMESTAMPTZ))::DATE et_date,
    CASE WHEN sport='NBA' THEN CASE code_home WHEN 'UTA' THEN 'UTAH' WHEN 'NOP' THEN 'NO' WHEN 'GSW' THEN 'GS' WHEN 'LPHI' THEN 'PHI' WHEN 'SAS' THEN 'SA' WHEN 'NYK' THEN 'NY' WHEN 'WAS' THEN 'WSH' WHEN 'OR' THEN 'ORL' WHEN 'DA' THEN 'DAL' ELSE code_home END
         WHEN sport='NHL' THEN CASE code_home WHEN 'TB' THEN 'TBL' WHEN 'SJ' THEN 'SJS' WHEN 'LA' THEN 'LAK' WHEN 'NJ' THEN 'NJD' WHEN 'APHI' THEN 'PHI' WHEN 'EA' THEN 'SEA' WHEN 'FL' THEN 'FLA' ELSE code_home END
         WHEN sport='NFL' THEN CASE code_home WHEN 'LAR' THEN 'LA' WHEN 'IN' THEN 'CIN' WHEN 'AL' THEN 'BAL' WHEN 'JAC' THEN 'JAX' WHEN 'TBB' THEN 'TB' WHEN 'KCC' THEN 'KC' ELSE code_home END
         ELSE code_home END ch,
    CASE WHEN sport='NBA' THEN CASE code_away WHEN 'UTA' THEN 'UTAH' WHEN 'NOP' THEN 'NO' WHEN 'GSW' THEN 'GS' WHEN 'LPHI' THEN 'PHI' WHEN 'SAS' THEN 'SA' WHEN 'NYK' THEN 'NY' WHEN 'WAS' THEN 'WSH' WHEN 'OR' THEN 'ORL' WHEN 'DA' THEN 'DAL' ELSE code_away END
         WHEN sport='NHL' THEN CASE code_away WHEN 'TB' THEN 'TBL' WHEN 'SJ' THEN 'SJS' WHEN 'LA' THEN 'LAK' WHEN 'NJ' THEN 'NJD' WHEN 'APHI' THEN 'PHI' WHEN 'EA' THEN 'SEA' WHEN 'FL' THEN 'FLA' ELSE code_away END
         WHEN sport='NFL' THEN CASE code_away WHEN 'LAR' THEN 'LA' WHEN 'IN' THEN 'CIN' WHEN 'AL' THEN 'BAL' WHEN 'JAC' THEN 'JAX' WHEN 'TBB' THEN 'TB' WHEN 'KCC' THEN 'KC' ELSE code_away END
         ELSE code_away END ca
  FROM read_parquet('{MAP}') WHERE sport IN ('NBA','NHL','NFL')
)
SELECT m.sport, m.event_ticker, m.et_date,
       coalesce(g1.home_score, g2.home_score, g3.home_score) home_score,
       coalesce(g1.away_score, g2.away_score, g3.away_score) away_score,
       coalesce(g1.home, g2.home, g3.home_team) src_home,
       coalesce(g1.away, g2.away, g3.away_team) src_away
FROM m
LEFT JOIN read_parquet('research/runpod_gpu/batch19_build/data/nba_games.parquet') g1
  ON m.sport='NBA' AND m.et_date=CAST(g1.date AS DATE) AND m.ch=g1.home AND m.ca=g1.away
LEFT JOIN read_parquet('research/runpod_gpu/batch19_build/data/nhl_games.parquet') g2
  ON m.sport='NHL' AND m.et_date=CAST(g2.date AS DATE) AND m.ch=g2.home AND m.ca=g2.away
LEFT JOIN read_parquet('research/runpod_gpu/batch19_build/data/nfl_games.parquet') g3
  ON m.sport='NFL' AND m.et_date=CAST(g3.gameday AS DATE) AND m.ch=g3.home_team AND m.ca=g3.away_team
QUALIFY row_number() OVER (PARTITION BY m.sport, m.event_ticker ORDER BY m.et_date) = 1
""").fetchdf()
ev_scores["et_date"] = ev_scores["et_date"].astype(str)
print("ev_scores total", len(ev_scores), "with score", ev_scores.home_score.notna().sum())
panel = panel.merge(ev_scores[["sport","event_ticker","home_score","away_score"]], on=["sport","event_ticker"], how="left")

def grade_row(r):
    if r["sport"] == "NCAAB":
        return np.nan, False  # graded below via results
    hs, as_ = r["home_score"], r["away_score"]
    if pd.isna(hs) or pd.isna(as_):
        return np.nan, False
    mkt = r["market"]
    side = r["side"]
    if mkt == "total":
        t = hs + as_
        if t == r["line"]: return np.nan, True
        yes_hit = 1.0 if t > r["line"] else 0.0
        return (yes_hit if side == "yes" else 1-yes_hit), False
    team = r["team"]
    if pd.isna(team): return np.nan, False
    if team == r["book_home"]:
        ts, os_ = hs, as_
    elif team == r["book_away"]:
        ts, os_ = as_, hs
    else:
        return np.nan, False
    if mkt in ("moneyline","h2h"):
        if ts == os_: return np.nan, True
        yes_hit = 1.0 if ts > os_ else 0.0
    elif mkt == "spread":
        margin = ts - os_
        if margin == r["line"]: return np.nan, True
        yes_hit = 1.0 if margin > r["line"] else 0.0
    else:
        return np.nan, False
    return (yes_hit if side == "yes" else 1-yes_hit), False

res = panel.apply(grade_row, axis=1, result_type="expand")
panel["hit"] = res[0].astype(float)
panel["push"] = res[1].astype(bool)

# NCAAB outcomes from results.jsonl
import pandas as pd
rdf = pd.read_json(ROOT/"research/forward_tracker/results.jsonl", lines=True)
rdf = rdf[rdf["status"].isin(["finalized","determined"]) & rdf["result"].isin(["yes","no"])][["ticker","result"]].drop_duplicates("ticker")
rdf["res_yes"] = (rdf["result"] == "yes").astype(float)
panel = panel.merge(rdf[["ticker","res_yes"]], on="ticker", how="left")
mask = panel.sport == "NCAAB"
panel.loc[mask, "hit"] = np.where(panel.loc[mask,"side"]=="yes", panel.loc[mask,"res_yes"], 1-panel.loc[mask,"res_yes"])
panel["res_yes"] = None
print("grading coverage by sport/market:")
print(panel.assign(graded=panel.hit.notna()).groupby(["sport","market"]).agg(n=("ticker","size"), graded=("graded","sum"), push=("push","sum")).to_string())

# 4. close mid (last pregame quote before game start)
close_q = con.execute(f"""
WITH q AS (
  SELECT sport, ticker, side, bid, ask,
         CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS snap_ts,
         CAST(game_start_utc AS TIMESTAMPTZ) AS start_ts
  FROM read_parquet('{QTL}')
  WHERE pregame AND ask_valid AND bid IS NOT NULL AND ask IS NOT NULL AND side IN ('yes','no')
    AND snapshot_ts_utc IS NOT NULL AND game_start_utc IS NOT NULL
),
r AS (SELECT q.*, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY snap_ts DESC) rn FROM q WHERE snap_ts < start_ts)
SELECT ticker, side, (bid+ask)/2.0 AS close_mid, bid AS close_bid, ask AS close_ask, snap_ts AS close_snap_ts
FROM r WHERE rn = 1
""").fetchdf()
panel = panel.merge(close_q, on=["ticker","side"], how="left")
panel["close_mid"] = pd.to_numeric(panel["close_mid"], errors="coerce")
panel["move_mid"] = panel["close_mid"] - panel["entry_mid"]

# 5. filters
panel_all = panel.copy()
f = panel.copy()
f = f[f.hit.notna() & (~f.push) & (f.ask > 0) & (f.ask < 1) & (f.spread_ks <= 0.05+1e-9) & (f.offset_std.abs() <= 2.0)].copy()
f["fee"] = np.ceil(np.round(0.07*f.ask*(1-f.ask)*100, 8))/100.0
f["profit"] = f.hit - f.ask - f.fee
f["fee_pre"] = 0.0
f["et_date"] = f.et_date.astype(str)
f["game_cluster"] = f.event_ticker
print("filtered panel rows", len(f), "dates", f.et_date.nunique(), "games", f.event_ticker.nunique())
print(f.groupby(["sport","market"]).agg(n=("ticker","size"),dates=("et_date","nunique"),graded=("hit","size")).to_string())
print("date counts", f.et_date.value_counts().sort_index().to_dict())
print("close coverage", f.close_mid.notna().mean(), "by sport", f.assign(cc=f.close_mid.notna()).groupby("sport").cc.mean().round(3).to_dict())
f.to_parquet(W/"panel_filtered.parquet", index=False)
print("saved panel_filtered.parquet")
