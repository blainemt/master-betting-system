#!/usr/bin/env python3
"""FBQ-1001 prototype: inspect synchronized Kalshi-vs-book as-of-entry panel feasibility."""
import duckdb, pandas as pd, numpy as np
from pathlib import Path
from scipy.stats import norm

ROOT = Path("/workspace/master-betting")
W = ROOT / "research/freebuff_runs/fbq1001_work"
W.mkdir(parents=True, exist_ok=True)
con = duckdb.connect()
con.execute("SET threads=2; SET memory_limit='2GB'")

QTL = "research/model_continuous/quote_time_log/log/*.parquet"
MAP = "research/freebuff_runs/fbq988_work/kalshi_book_event_map_strict.parquet"

h = con.execute("""
SELECT league, market, stddev(CASE WHEN market='spread' THEN home_margin + line ELSE actual_total - line END) sd
FROM read_parquet('research/freebuff_runs/fbq_fs_20261229_1455_0086_work/inputs/hist_games.parquet')
WHERE date_et < '2026-07-01' AND market IN ('spread','total') AND line IS NOT NULL
GROUP BY 1,2
""").fetchdf()
sig = {(r.league, r.market): float(r.sd) for r in h.itertuples()}
print("sigmas", sig)

q = f"""
WITH quotes AS (
  SELECT sport, event_ticker, game_key, ticker, market_type, line, side,
         bid, ask, yes_sub_title, snapshot_ts_utc, game_start_utc,
         CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS snap_ts,
         CAST(game_start_utc AS TIMESTAMPTZ) AS start_ts,
         volume, open_interest
  FROM read_parquet('{QTL}')
  WHERE pregame AND ask_valid AND bid IS NOT NULL AND ask IS NOT NULL
    AND side IN ('yes','no') AND market_type IN ('moneyline','spread','total')
    AND snapshot_ts_utc IS NOT NULL AND game_start_utc IS NOT NULL
),
m AS (
  SELECT event_ticker, sport AS map_sport, book_eid, book_away, book_home,
         code_away, code_home, dt_min
  FROM read_parquet('{MAP}')
),
entry AS (
  SELECT q.*, (q.start_ts - INTERVAL 60 MINUTE) AS entry_ts
  FROM quotes q INNER JOIN m ON q.event_ticker = m.event_ticker
),
ranked AS (
  SELECT e.*, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY snap_ts DESC) rn
  FROM entry e WHERE snap_ts <= entry_ts
)
SELECT q.*, m.book_eid, m.book_away, m.book_home, m.code_away, m.code_home, m.dt_min,
       timezone('America/New_York', q.start_ts)::DATE AS et_date,
       (epoch(q.entry_ts) - epoch(q.snap_ts))/60.0 AS k_age_min
FROM ranked q JOIN m ON q.event_ticker = m.event_ticker
WHERE rn = 1
"""
ent = con.execute(q).fetchdf()
print("entry rows", len(ent), "tickers", ent.ticker.nunique(), "dates", ent.et_date.nunique())
print(ent.groupby(["sport","market_type"]).size().to_string())

def team_for(row):
    suf = row["ticker"].split("-")[-1]
    ch, ca = row["code_home"], row["code_away"]
    if row["market_type"] == "moneyline":
        if suf == ch: return row["book_home"]
        if suf == ca: return row["book_away"]
        return None
    if row["market_type"] == "spread":
        if ch and suf.startswith(ch): return row["book_home"]
        if ca and suf.startswith(ca): return row["book_away"]
        return None
    return None
ent["team"] = ent.apply(team_for, axis=1)
ent["team_ok"] = ent["team"].notna()
print("\nteam mapping:")
print(ent[ent.market_type.isin(["moneyline","spread"])].groupby(["sport","market_type"]).team_ok.agg(["sum","count"]).to_string())

con.register("ent_df", ent)
h2 = con.execute("""
SELECT e.sport, e.ticker, e.side, e.event_ticker, e.et_date, e.market_type, e.line, e.ask, e.bid,
       e.k_age_min, e.start_ts, e.entry_ts, e.snap_ts, e.team, e.book_eid,
       e.game_key, e.volume, e.open_interest, e.yes_sub_title,
       b.snapshot_ts AS book_snapshot_ts, b.fair AS book_fair_team, b.n_books,
       b.overround, b.commence_time, e.code_home, e.code_away
FROM ent_df e
ASOF JOIN (
  SELECT event_id, CAST(snapshot_ts AS TIMESTAMPTZ) AS snapshot_ts, outcome, fair, n_books,
         overround, commence_time
  FROM read_parquet('research/freebuff_runs/fbq988_work/book_game_main_h2h.parquet')
) b
ON e.book_eid = b.event_id AND e.team = b.outcome AND e.entry_ts >= b.snapshot_ts
WHERE e.market_type = 'moneyline' AND e.team IS NOT NULL
""").fetchdf()
print("\nh2h matched rows", len(h2), "dates", h2.et_date.nunique() if len(h2) else 0)
if len(h2):
    h2["book_age_min"] = (h2.entry_ts - h2.book_snapshot_ts).dt.total_seconds()/60
    print(h2[["k_age_min","book_age_min","n_books"]].quantile([0,.1,.25,.5,.75,.9,1]).to_string())
    print("by sport", h2.groupby("sport").size().to_dict())

sp = con.execute("""
SELECT e.sport, e.ticker, e.side, e.event_ticker, e.et_date, e.market_type, e.line, e.ask, e.bid,
       e.k_age_min, e.start_ts, e.entry_ts, e.snap_ts, e.team, e.book_eid,
       e.game_key, e.volume, e.open_interest, e.yes_sub_title,
       b.snapshot_ts AS book_snapshot_ts, b.fair AS book_fair_team, b.point AS book_point,
       b.n_books, b.overround, b.commence_time, e.code_home, e.code_away
FROM ent_df e
ASOF JOIN (
  SELECT event_id, CAST(snapshot_ts AS TIMESTAMPTZ) AS snapshot_ts, outcome, point, fair, n_books,
         overround, commence_time
  FROM read_parquet('research/freebuff_runs/fbq988_work/book_game_main_spread.parquet')
) b
ON e.book_eid = b.event_id AND e.team = b.outcome AND e.entry_ts >= b.snapshot_ts
WHERE e.market_type = 'spread' AND e.team IS NOT NULL
""").fetchdf()
print("\nspread matched rows", len(sp), "dates", sp.et_date.nunique() if len(sp) else 0)
if len(sp):
    sp["book_age_min"] = (sp.entry_ts - sp.book_snapshot_ts).dt.total_seconds()/60
    print(sp[["k_age_min","book_age_min","n_books","line","book_point"]].quantile([0,.1,.25,.5,.75,.9,1]).to_string())
    print("by sport", sp.groupby("sport").size().to_dict())
    print(sp[["sport","ticker","side","line","book_point","book_fair_team","team"]].head(4).to_string())

tot = con.execute("""
SELECT e.sport, e.ticker, e.side, e.event_ticker, e.et_date, e.market_type, e.line, e.ask, e.bid,
       e.k_age_min, e.start_ts, e.entry_ts, e.snap_ts, e.book_eid,
       e.game_key, e.volume, e.open_interest, e.yes_sub_title,
       b.snapshot_ts AS book_snapshot_ts, b.main_fair, b.main_point,
       b.main_n_books AS n_books, b.overround, b.commence_time, e.code_home, e.code_away
FROM ent_df e
ASOF JOIN (
  SELECT event_id, CAST(snapshot_ts AS TIMESTAMPTZ) AS snapshot_ts, main_point, main_fair,
         main_n_books, overround, commence_time
  FROM read_parquet('research/freebuff_runs/fbq988_work/book_game_main_total.parquet')
) b
ON e.book_eid = b.event_id AND e.entry_ts >= b.snapshot_ts
WHERE e.market_type = 'total'
""").fetchdf()
print("\ntotal matched rows", len(tot), "dates", tot.et_date.nunique() if len(tot) else 0)
if len(tot):
    tot["book_age_min"] = (tot.entry_ts - tot.book_snapshot_ts).dt.total_seconds()/60
    print(tot[["k_age_min","book_age_min","n_books","line","main_point"]].quantile([0,.1,.25,.5,.75,.9,1]).to_string())
    print("by sport", tot.groupby("sport").size().to_dict())

print("hist leagues", sorted(set(k[0] for k in sig)))
parts=[]
for df,kind in [(h2,"h2h"),(sp,"spread"),(tot,"total")]:
    if len(df)==0: continue
    d=df.copy()
    if kind=="h2h":
        p_yes=d.book_fair_team.values
    elif kind=="spread":
        s=np.array([sig.get((l.upper(),'spread'),np.nan) for l in d.sport])
        mu=s*norm.ppf(np.clip(d.book_fair_team.values,1e-4,1-1e-4))
        p_yes=norm.sf((d.line.values + d.book_point.values - mu)/s)
    else:
        s=np.array([sig.get((l.upper(),'total'),np.nan) for l in d.sport])
        mu=s*norm.ppf(np.clip(d.main_fair.values,1e-4,1-1e-4))
        p_yes=norm.sf((d.line.values - d.main_point.values - mu)/s)
    d["p_yes"]=p_yes
    d["fair_sel"]=np.where(d.side=="yes", p_yes, 1-p_yes)
    d["div"]=d.fair_sel - d.ask
    d["spread_ks"]=d.ask-d.bid
    d["market"]=kind
    if kind=="spread":
        d["offset_std"]=(d.line.values + d.book_point.values)/np.array([sig.get((l.upper(),'spread'),np.nan) for l in d.sport])
    elif kind=="total":
        d["offset_std"]=(d.line.values - d.main_point.values)/np.array([sig.get((l.upper(),'total'),np.nan) for l in d.sport])
    else:
        d["offset_std"]=0.0
    parts.append(d[["sport","ticker","side","event_ticker","et_date","market","line","ask","bid","spread_ks",
                    "fair_sel","div","k_age_min","book_age_min","n_books","overround","book_eid","game_key",
                    "code_home","code_away","volume","open_interest","start_ts","entry_ts","offset_std"]])
panel=pd.concat(parts,ignore_index=True)
for c in ["ask","bid","spread_ks","fair_sel","div","k_age_min","book_age_min","offset_std"]:
    panel[c]=pd.to_numeric(panel[c],errors="coerce")
panel=panel[np.isfinite(panel["div"]) & (panel["ask"]>0) & (panel["ask"]<1) & (panel["spread_ks"]<=0.05+1e-9)]
print("date dtype", panel["et_date"].dtype)
print("\npanel after spread<=0.05", len(panel), "dates", panel["et_date"].nunique())
print(panel.groupby(["sport","market"]).agg(n=("ticker","size"), dates=("et_date","nunique"),
      pos=("div",lambda x:(x>0).sum()), med_ask=("ask","median")).to_string())
print("\nage distributions (min):")
print(panel[["k_age_min","book_age_min"]].quantile([0,.1,.25,.5,.75,.9,.95,1]).to_string())
print("\ndates counts:", panel["et_date"].astype(str).value_counts().sort_index().to_dict())
print("near-main |offset_std|<=1:", int((panel["offset_std"].abs()<=1.0).sum()), "of", len(panel))
nm=panel[panel["offset_std"].abs()<=1.0].copy()
print("near-main by sport/market:\n", nm.groupby(["sport","market"]).agg(n=("ticker","size"),dates=("et_date","nunique"),pos=("div",lambda x:(x>0).sum()),med_ask=("ask","median")).to_string())
print("ask bands near-main:\n", pd.cut(nm.ask,[0,0.2,0.35,0.5,0.65,0.8,0.95,1.0]).value_counts().sort_index().to_string())
nm["age_diff"]=nm.book_age_min-nm.k_age_min
print("age_diff quantiles:", nm.age_diff.quantile([0,.1,.25,.5,.75,.9,1]).round(1).to_dict())
for name,cond in [("sync_max35",(nm.k_age_min<=35)&(nm.book_age_min<=35)),("sync_max30_nb3",(nm.k_age_min<=30)&(nm.book_age_min<=30)&(nm.n_books>=3)),("stale_bk60",(nm.book_age_min>60)),("stale_bk60_k30",(nm.book_age_min>60)&(nm.k_age_min<=30)),("asym_gt30",(nm.age_diff>30)),("asym_gt60",(nm.age_diff>60))]:
    s=nm[cond]
    print(name,"n",len(s),"dates",s.et_date.nunique(),"pos",int((s["div"]>0).sum()),"sports",s.sport.value_counts().to_dict())
print("n_books distribution near-main:\n", nm.n_books.quantile([0,.1,.25,.5,.75,.9,1]).to_dict())
panel.to_parquet(W/"proto_panel.parquet", index=False)
ent.to_parquet(W/"proto_entry.parquet", index=False)
print("saved proto_panel.parquet")
