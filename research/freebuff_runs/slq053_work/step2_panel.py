#!/usr/bin/env python3
"""SLQ-053 Step 2: causal per-ticker spread-compression history + decision entries.

Read-only inputs: quote_time_log/log/*.parquet, forward_tracker/results.jsonl.
Outputs under research/freebuff_runs/slq053_work/ only.
"""
import glob, json, time
from pathlib import Path
import duckdb, numpy as np, pandas as pd

T0=time.time()
ROOT=Path("/workspace/master-betting")
OUT=ROOT/"research/freebuff_runs/slq053_work"
FILES=sorted(glob.glob(str(ROOT/"research/model_continuous/quote_time_log/log/snap_*.parquet")))
RES=ROOT/"research/forward_tracker/results.jsonl"
ET_SPORTS=("NCAAB","NBA","NHL")
def log(m): print(f"[step2 {time.time()-T0:6.1f}s] {m}", flush=True)

res={}
with open(RES) as fh:
    for line in fh:
        try:o=json.loads(line)
        except:continue
        if o.get("status")=="finalized" and o.get("result") in ("yes","no"):
            res[str(o["ticker"])]=o["result"]
rd=pd.DataFrame({"ticker":list(res.keys()),"result":list(res.values())})
farr="["+",".join("'"+f+"'" for f in FILES)+"]"
con=duckdb.connect(); con.execute("SET threads=4"); con.register("res",rd)

q=f"""
WITH q AS (
 SELECT t.ticker, t.side, t.sport, t.series, t.game_key AS gid,
        CAST(t.snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
        CAST(t.game_start_utc AS TIMESTAMPTZ) AS gs,
        t.minutes_to_tip AS mtt, t.bid, t.ask, (t.ask-t.bid) AS spread,
        t.yes_bid_size, t.yes_ask_size, t.volume, t.model_p, r.result,
        CAST(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
 FROM read_parquet({farr}, union_by_name=True) t JOIN res r USING(ticker)
 WHERE t.sport IN ('NCAAB','NBA','NHL')
   AND t.side IN ('yes','no') AND t.pregame AND t.ask_valid
   AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=-1e-9
   AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
), x AS (
 SELECT q.*,
   count(*) OVER (PARTITION BY ticker,side ORDER BY ts ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS n_prior,
   first_value(spread) OVER (PARTITION BY ticker,side ORDER BY ts ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS first_spread,
   max(spread) OVER (PARTITION BY ticker,side ORDER BY ts ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS max_spread_prior,
   min(spread) OVER (PARTITION BY ticker,side ORDER BY ts ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS min_spread_prior,
   lag(spread) OVER (PARTITION BY ticker,side ORDER BY ts) AS prev_spread,
   lag(ask) OVER (PARTITION BY ticker,side ORDER BY ts) AS prev_ask,
   lag(mtt) OVER (PARTITION BY ticker,side ORDER BY ts) AS prev_mtt,
   last_value(CASE WHEN spread>=0.03-1e-9 THEN mtt END IGNORE NULLS)
     OVER (PARTITION BY ticker,side ORDER BY ts ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS last_wide_mtt,
   sum(CASE WHEN spread>=0.03-1e-9 THEN 1 ELSE 0 END)
     OVER (PARTITION BY ticker,side ORDER BY ts ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS n_prior_wide,
   sum(CASE WHEN spread<=0.02+1e-9 THEN 1 ELSE 0 END)
     OVER (PARTITION BY ticker,side ORDER BY ts ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS n_prior_tight,
   min(ask) OVER (PARTITION BY ticker,side ORDER BY ts ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS future_min_ask,
   last_value(ask) OVER (PARTITION BY ticker,side ORDER BY ts ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS future_last_ask,
   min(mtt) OVER (PARTITION BY ticker,side ORDER BY ts ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS future_min_mtt,
   count(*) OVER (PARTITION BY ticker,side ORDER BY ts ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS n_future,
   last_value(ask) OVER (PARTITION BY ticker,side ORDER BY ts ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS last_snap_ask,
   min(mtt) OVER (PARTITION BY ticker,side ORDER BY ts ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS last_snap_mtt,
   count(*) OVER (PARTITION BY ticker,side) AS n_snaps
 FROM q
)
SELECT * FROM x
"""
df=con.execute(q).fetchdf(); con.close()
df["sd"]=df["sd"].astype(str)
df=df[~df["sd"].isin(["2026-11-28","2026-11-29"])].copy()
for c in ["mtt","bid","ask","spread","first_spread","max_spread_prior","min_spread_prior","prev_spread",
          "prev_ask","prev_mtt","last_wide_mtt","n_prior","n_prior_wide","n_prior_tight",
          "future_min_ask","future_last_ask","future_min_mtt","n_future","last_snap_ask","last_snap_mtt",
          "n_snaps","model_p","volume","yes_bid_size","yes_ask_size"]:
    df[c]=pd.to_numeric(df[c],errors="coerce")
df["hit"]=(df["result"].to_numpy()==df["side"].to_numpy()).astype(np.int8)
df["ts"]=pd.to_datetime(df["ts"],utc=True)
log(f"panel built rows={len(df):,} tickers={df['ticker'].nunique():,} dates={df['sd'].nunique()}")

panel_path=OUT/"panel.parquet"
df.to_parquet(panel_path,index=False)
log(f"wrote {panel_path.name} {panel_path.stat().st_size/1e6:.1f} MB")

# Classify causal spread regime for every snapshot
tight=df["spread"].to_numpy(float)<=0.02+1e-9
prior_wide=(df["max_spread_prior"].to_numpy(float)>=0.03-1e-9) & (df["n_prior"].to_numpy(float)>0)
prior_tight=(df["min_spread_prior"].to_numpy(float)<=0.02+1e-9) & (df["n_prior"].to_numpy(float)>0)
R=np.full(len(df),"R3b_always_wide",dtype=object)
R[tight & ~prior_wide]="R1_always_tight"
R[tight & prior_wide]="R2_compressed"
R[~tight & prior_tight]="R3a_widened_from_tight"
df["regime"]=R
df["is_tight"]=tight.astype(np.int8)
df["n_future"]=df["n_future"].fillna(0).astype(int)
df["has_future"]=(df["n_future"]>0).astype(np.int8)

# Filter to eligible decision rows (spread <= 5c, mtt <= 240)
d=df[(df["spread"]<=0.0500001)&(df["mtt"]<=240.0)].copy()
log(f"eligible decision pool rows={len(d):,}")

def select_decisions(d, name, lo, hi, target, mode):
    s=d[(d.mtt>lo)&(d.mtt<=hi)].copy()
    if mode=="nearest":
        s["dkey"]=(s.mtt-target).abs()
        s=s.sort_values(["ticker","side","dkey","ts"])
    elif mode=="last":
        s["dkey"]=s.mtt
        s=s.sort_values(["ticker","side","dkey","ts"])
    elif mode=="first_compressed":
        s=s[s.is_tight==1]
        s=s[(s.max_spread_prior>=0.03-1e-9)&(s.n_prior>0)]
        s["dkey"]=s.ts
        s=s.sort_values(["ticker","side","dkey"])
    s=s.drop_duplicates(["ticker","side"],keep="first").drop(columns=["dkey"]).copy()
    s["decision"]=name
    log(f"  {name}: rows={len(s):,} dates={s.sd.nunique()} regimes={s.regime.value_counts().to_dict()}")
    return s

dec=[
  select_decisions(d,"D_late",15.0,60.0,30.0,"nearest"),
  select_decisions(d,"D_mid",45.0,120.0,75.0,"nearest"),
  select_decisions(d,"D_final",5.0,240.0,0.0,"last"),
  select_decisions(d,"D_trigger",5.0,240.0,0.0,"first_compressed"),
]
ent=pd.concat(dec,ignore_index=True)

# Exact fees
mf=lambda p: np.ceil(0.0175*np.asarray(p,float)*(1-np.asarray(p,float))*100-1e-12)/100
tf=lambda p: np.ceil(0.07*np.asarray(p,float)*(1-np.asarray(p,float))*100-1e-12)/100
bid=ent.bid.to_numpy(float); ask=ent.ask.to_numpy(float)
fma=ent.future_min_ask.to_numpy(float); has_f=ent.has_future.to_numpy(bool)
afb=ent.last_snap_ask.to_numpy(float); hit=ent.hit.to_numpy(float)
L1=ent["L_bid"]=bid
L2=ent["L_bid1c"]=np.maximum(bid,np.minimum(bid+0.01,ask-0.01))
ent["fill_bid"]=(has_f & (fma<=L1+1e-9)).astype(np.int8)
ent["fill_bid1c"]=(has_f & (fma<=L2+1e-9)).astype(np.int8)
ent["fill_raw"]=(has_f & (fma<=bid+0.01+1e-9)).astype(np.int8)
ent["cost_bid"]=L1+mf(L1)
ent["cost_bid1c"]=L2+mf(L2)
ent["taker_cost"]=ask+tf(ask)
ent["fallback_cost"]=afb+tf(afb)
ent["slippage_c"]=(afb-ask)*100.0
ent["pnl_p0"]=hit-ent["taker_cost"]
ent["pnl_p1"]=ent["fill_bid"]*(hit-ent["cost_bid"])
ent["pnl_p2"]=ent["fill_bid1c"]*(hit-ent["cost_bid1c"])
ent["pnl_p3"]=np.where(ent["fill_bid"]==1,hit-ent["cost_bid"],hit-ent["fallback_cost"])
ent["deployed_p0"]=1.0
ent["deployed_p1"]=ent["fill_bid"].astype(float)
ent["deployed_p2"]=ent["fill_bid1c"].astype(float)
ent["deployed_p3"]=1.0
ent["capital_p0"]=ent["taker_cost"]
ent["capital_p1"]=ent["fill_bid"]*ent["cost_bid"]
ent["capital_p2"]=ent["fill_bid1c"]*ent["cost_bid1c"]
ent["capital_p3"]=np.where(ent["fill_bid"]==1,ent["cost_bid"],ent["fallback_cost"])
ent["band"]=pd.cut(bid,[0,0.15,0.40,0.70,0.90,1.0],labels=["<15","15-40","40-70","70-90","90+"]).astype(str)
ent["band3"]=pd.cut(bid,[0.15,0.40,0.70,0.90],labels=["15-40","40-70","70-90"]).astype(str)
GAME_SERIES={"KXNCAAMBGAME","KXNCAAMBSPREAD","KXNCAAMBTOTAL","KXNBAGAME","KXNBASPREAD","KXNBATOTAL",
             "KXNHLGAME","KXNHLSPREAD","KXNHLTOTAL","KXNFLGAME","KXNFLSPREAD","KXNFLTOTAL"}
ent["tier"]=np.where(ent.series.isin(GAME_SERIES),"game_line","prop")

ent_path=OUT/"entries.parquet"
ent.to_parquet(ent_path,index=False)
log(f"wrote {ent_path.name} rows={len(ent):,} {ent_path.stat().st_size/1e6:.1f} MB")

# Structural audit summary
audit=dict(
    n_files=len(FILES),
    panel_rows=int(len(df)), panel_tickers=int(df.ticker.nunique()), panel_games=int(df.gid.nunique()),
    et_dates=int(df.sd.nunique()), date_min=str(df.sd.min()), date_max=str(df.sd.max()),
    n_excluded_nov28_29=0,
    status_counts={"finalized":len(res)},
    translated_main_fair_rows_used=0,
    spread_distribution_cents={str(int(round(k*100))):int(v) for k,v in df.spread.round(2).value_counts().sort_index().items() if k<=0.10},
    decision_counts={k:int(sum(dec[i].decision==k)) for i,k in enumerate(["D_late","D_mid","D_final","D_trigger"])},
    entries_rows=int(len(ent)),
)
(OUT/"panel_audit.json").write_text(json.dumps(audit,indent=2))
print(json.dumps(audit,indent=2))
print(f"DONE {time.time()-T0:.1f}s")
