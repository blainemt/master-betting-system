#!/usr/bin/env python3
"""SLQ-053 Step 1: forensic reconstruction of FBQ-481 Late fill cohort + cadence audit."""
import glob, json, time
from pathlib import Path
import duckdb, numpy as np, pandas as pd

T0 = time.time()
ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs/slq053_work"
FILES = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
RES = ROOT / "research/forward_tracker/results.jsonl"

def log(m): print(f"[step1 {time.time()-T0:6.1f}s] {m}", flush=True)

res = {}
with open(RES) as fh:
    for line in fh:
        try: o = json.loads(line)
        except Exception: continue
        if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
            res[str(o["ticker"])] = o["result"]
log(f"settled={len(res)} files={len(FILES)}")

farr = "['" + "','".join(FILES) + "']"
con = duckdb.connect(); con.execute("SET threads=4")
rd = pd.DataFrame({"ticker": list(res.keys()), "result": list(res.values())})
con.register("res", rd)
q = f"""
WITH q AS (
  SELECT t.ticker, t.side, t.sport, t.series, t.game_key AS gid,
         CAST(t.snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
         CAST(t.game_start_utc AS TIMESTAMPTZ) AS gs,
         t.minutes_to_tip AS mtt, t.bid, t.ask, (t.ask-t.bid) AS spread,
         t.yes_bid_size, t.yes_ask_size, t.volume, t.model_p,
         CAST(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
         r.result
  FROM read_parquet({farr}, union_by_name=True) t JOIN res r USING(ticker)
  WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
    AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=-1e-9 AND (t.ask-t.bid)<=0.05
    AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
), x AS (
  SELECT q.*,
    min(ask) OVER (PARTITION BY ticker, side ORDER BY ts
                   ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS future_min_ask,
    lead(ts) OVER (PARTITION BY ticker, side ORDER BY ts) AS next_ts,
    lead(mtt) OVER (PARTITION BY ticker, side ORDER BY ts) AS next_mtt,
    row_number() OVER (PARTITION BY ticker, side ORDER BY ts) AS rn,
    count(*) OVER (PARTITION BY ticker, side) AS n_snap
  FROM q
)
SELECT * FROM x
"""
df = con.execute(q).fetchdf(); con.close()
df["sd"] = df["sd"].astype(str)
df = df[~df["sd"].isin(["2026-11-28","2026-11-29"])].copy()
for c in ["mtt","bid","ask","spread","future_min_ask","next_mtt","model_p","volume","yes_bid_size","yes_ask_size","rn","n_snap"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
df["hit"] = (df["result"] == df["side"]).astype(int)
log(f"panel rows={len(df):,} tickers={df['ticker'].nunique():,} dates={df['sd'].nunique()}")

# FBQ-481 exact entry reproduction: windows early(120,240], mid(45,120], late(5,45],
# 1c spread, nearest target, require future_min_ask notna
WINDOWS = [("early",120.,240.,180.),("mid",45.,120.,82.5),("late",5.,45.,25.)]
parts=[]
for w, lo, hi, tgt in WINDOWS:
    s = df[(df.mtt>lo)&(df.mtt<=hi)&(df.spread<=0.011)&df.future_min_ask.notna()].copy()
    s["dist"]=(s.mtt-tgt).abs()
    s=s.sort_values(["ticker","side","dist","ts"]).drop_duplicates(["ticker","side"],keep="first")
    s["window"]=w
    parts.append(s)
ent=pd.concat(parts,ignore_index=True)
ent["fill_bid"]=(ent.future_min_ask<=ent.bid+1e-9).astype(int)
log(f"FBQ-481 repro entries={len(ent)} late={sum(ent.window=='late')} late_fills={sum((ent.window=='late')&(ent.fill_bid==1))}")

late=ent[ent.window=="late"].copy()
lf=late[late.fill_bid==1].copy()
lf["gap_next_min"]=lf.next_mtt - lf.mtt if "next_mtt" in lf else np.nan
lf["taker_fee"]=np.ceil(0.07*lf.ask*(1-lf.ask)*100)/100
lf["maker_fee"]=np.ceil(0.0175*lf.bid*(1-lf.bid)*100)/100
lf["roi_fill"]=(lf.hit-lf.bid-lf.maker_fee)/(lf.bid+lf.maker_fee)
cols=["sd","gid","ticker","side","sport","series","mtt","bid","ask","spread","future_min_ask",
      "next_mtt","hit","fill_bid","roi_fill","ts","gs","volume","model_p"]
lf_sorted=lf.sort_values(["sd","gid","ticker","side"])[cols]
lf_sorted.to_json(OUT/"fbq481_late_fills.json",orient="records",indent=1)
print("\n=== LATE FILLS (21) ===")
print(lf_sorted[["sd","gid","ticker","side","sport","mtt","bid","ask","spread","future_min_ask","next_mtt","hit","roi_fill"]].to_string(index=False))
print("\nLate fills by date:", lf.groupby("sd").agg(n=("hit","size"),y=("hit","mean"),roi=("roi_fill","mean")).to_string())
print("Late fills by sport:", lf.groupby("sport").agg(n=("hit","size"),y=("hit","mean")).to_string())
print("Late fills by band:", pd.cut(lf.bid,[0,.4,.7,.91]).value_counts().to_string())

# Cadence across all ET dates: last snapshot mtt, count late snapshots, count with future
print("\n=== CADENCE BY DATE ===")
allq=df[df.sport.isin(["NCAAB","NBA","NHL"])]
last=allq.groupby(["ticker","side"]).agg(last_mtt=("mtt","min"),n_snaps=("mtt","size")).reset_index()
late_rows=allq[(allq.mtt>5)&(allq.mtt<=45)]
late_fut=late_rows[late_rows.future_min_ask.notna()]
cad=allq.groupby("sd").agg(rows=("mtt","size"),tickers=("ticker","nunique"),games=("gid","nunique"),
                           late_rows=("mtt",lambda s: int(((s>5)&(s<=45)).sum())))
cad["late_with_fut"]=late_fut.groupby("sd").size().reindex(cad.index).fillna(0).astype(int)
# merge last_mtt median by date
lm=allq.merge(last,on=["ticker","side"])
c2=lm.groupby("sd").agg(last_mtt_med=("last_mtt","median"),last_mtt_p10=("last_mtt",lambda s: float(np.percentile(s,10))),
                        snaps_per_side_med=("n_snaps","median"))
cad=cad.join(c2)
# game start hour ET distribution
gh=allq.drop_duplicates("gid").assign(hr=lambda x: pd.to_datetime(x.gs).dt.tz_convert("America/New_York").dt.hour).groupby("sd")["hr"].agg(lambda s: str(sorted(s.unique().tolist())))
cad["game_start_hr_et"]=gh
cad.to_csv(OUT/"cadence_by_date.csv")
print(cad.to_string())

# Which dates produce FBQ-481 late entries/fills
print("\nLate entries by date:", late.groupby("sd").agg(n=("hit","size"),fills=("fill_bid","sum")).to_string())
# Distribution of last snapshot mtt across all dates
print("\nLast-snapshot mtt quantiles overall:", np.percentile(last.last_mtt,[5,10,25,50,75,90,95]).round(2))
# Count games with a snapshot after T-45m
late_games=late_rows.groupby("sd")["gid"].nunique()
print("Distinct games with >=1 late snapshot per date:", late_games.to_dict())
print(f"\nDONE {time.time()-T0:.1f}s")
