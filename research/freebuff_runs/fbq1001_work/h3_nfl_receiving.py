#!/usr/bin/env python3
"""FBQ-1001 H3: NFL receiving-yard repeated one-sided pre-tip moves (audit + feasibility)."""
import pandas as pd, numpy as np, json
from pathlib import Path
from scipy import stats
ROOT=Path("/workspace/master-betting")
pl=pd.read_parquet(ROOT/"research/feature_mart/prop_lines/sport=americanfootball_nfl/part-0.parquet")
pl=pl[pl.market=="player_reception_yds"].copy()
pl["slate_date_et"]=pl["slate_date_et"].astype(str)
def season(d):
    y=int(d[:4]); m=int(d[5:7]); return f"{y}-{str(y+1)[-2:]}" if m>=8 else f"{y-1}-{str(y)[-2:]}"
pl["season"]=pl.slate_date_et.map(season)
# audit snapshot counts per event/player/season
ns=pl.groupby(["season","event_id","player"])["snapshot_ts"].nunique().reset_index(name="n_snap")
print("season snapshot structure:")
print(ns.groupby(["season","n_snap"]).size().to_string())
triple=ns[ns.n_snap>=3]
print("triple season events/players:", triple.groupby("season").agg(events=("event_id","nunique"),players=("player","nunique")).to_dict())
# aggregate consensus at each snapshot: modal line, median over_fair_novig at modal line
def consensus_row(g):
    mode_line=g["line"].mode().iloc[0]
    h=g[g.line==mode_line]
    return pd.Series({"modal_line":mode_line,"over_fair":h["over_fair_novig"].median(),
                      "n_books":h["book"].nunique()})
cons=pl.groupby(["season","event_id","player","slate_date_et","snapshot_ts"]).apply(consensus_row,include_groups=False).reset_index()
cons=cons.sort_values(["season","event_id","player","snapshot_ts"])
# build sequences for triple players
triple_keys=set(map(tuple,triple[["season","event_id","player"]].itertuples(index=False,name=None)))
cons["key"]=list(zip(cons.season,cons.event_id,cons.player))
cons=cons[cons.key.isin(triple_keys)].copy()
cons["step"]=cons.groupby("key").cumcount()
rows=[]
for key,g in cons.groupby("key"):
    g=g.sort_values("step")
    if len(g)<3: continue
    g=g[g.step<3]
    o,m,c=g.iloc[0],g.iloc[1],g.iloc[2]
    d1=m.over_fair-o.over_fair; d2=c.over_fair-m.over_fair
    sig="UP" if (d1>0.005 and d2>0.005) else ("DOWN" if (d1<-0.005 and d2<-0.005) else "NONE")
    rows.append(dict(season=key[0],event_id=key[1],player=key[2],date=o.slate_date_et,
                     open_fair=o.over_fair,mid_fair=m.over_fair,close_fair=c.over_fair,
                     open_line=o.modal_line,mid_line=m.modal_line,close_line=c.modal_line,
                     d1=d1,d2=d2,signal=sig,n_books_open=o.n_books,n_books_mid=m.n_books,n_books_close=c.n_books))
seq=pd.DataFrame(rows)
print("\nsequence signals by season:")
print(seq.groupby(["season","signal"]).size().to_string() if len(seq) else "none")
print("close_line != open_line frac", float((seq.close_line!=seq.open_line).mean()) if len(seq) else None)
# match outcomes from fs_parlay_legs NFL player_reception_yds (real-vig book_contract)
fs=pd.read_parquet(ROOT/"research/gb200_zero_miss/inputs/fs_parlay_legs.parquet",
                   columns=["sport","season","date","player_key","market","side","line","ask","fair","hit","price_source"])
fs=fs[(fs.sport=="NFL")&(fs.market=="player_reception_yds")&(fs.price_source=="book_contract")].copy()
fs["player_l"]=fs.player_key.str.lower().str.strip()
# check sides available per player-line
print("\nfs sides per line:", fs.groupby(["date","player_l","line"]).side.nunique().value_counts().to_dict())
print("fs rows",len(fs),fs.groupby(["season","side"]).size().to_dict())
fs_yes=fs[fs.side=="YES"].copy()
seq["player_l"]=seq.player.str.lower().str.strip()
m=seq.merge(fs_yes[["date","player_l","line","ask","fair","hit","season"]].rename(columns={"line":"fs_line","ask":"fs_ask","fair":"fs_fair","hit":"over_hit","season":"fs_season"}),
            left_on=["date","player_l","close_line"],right_on=["date","player_l","fs_line"],how="left")
print("\nmatched outcomes for triple sequences:", m.over_hit.notna().sum(), "/", len(m), "by season:",
      m.assign(matched=m.over_hit.notna()).groupby("season").matched.agg(["sum","count"]).to_dict())
# also try any line match if close_line fails (same player/date)
if m.over_hit.notna().sum()<len(m):
    fs_any=fs_yes.groupby(["date","player_l"]).agg(fs_line=("line","first"),fs_ask=("ask","first"),fs_fair=("fair","first"),over_hit=("hit","first")).reset_index()
    m2=m.merge(fs_any,on=["date","player_l"],how="left",suffixes=("","_any"))
    print("any-line matched:",m2.over_hit_any.notna().sum(),"/",len(m2))
# descriptive test on matched if enough
desc={}
mm=m[m.over_hit.notna()].copy()
if len(mm):
    # for UP move we take Over; DOWN we take Under = 1 - over_hit
    mm["sel_hit"]=np.where(mm.signal=="UP",mm.over_hit,np.where(mm.signal=="DOWN",1-mm.over_hit,np.nan))
    mm["sel_fair"]=np.where(mm.signal=="UP",mm.fs_fair,1-mm.fs_fair)
    mm["sel_ask"]=np.where(mm.signal=="UP",mm.fs_ask,1-mm.fs_ask)
    sig=mm[mm.signal.isin(["UP","DOWN"])].copy()
    desc["n_matched_sequences"]=int(len(mm)); desc["n_signal_sequences"]=int(len(sig))
    desc["by_season_signal"]=sig.groupby(["season","signal"]).size().to_dict() if len(sig) else {}
    desc["by_season_matched"]=mm.groupby("season").size().to_dict()
    if len(sig)>=5:
        desc["signal_hit"]=float(sig.sel_hit.mean()); desc["signal_fair"]=float(sig.sel_fair.mean())
        desc["signal_roi_pre"]=float((sig.sel_hit-sig.sel_ask).sum()/sig.sel_ask.sum())
        desc["by_season"]={}
        for s,g in sig.groupby("season"):
            if len(g):
                desc["by_season"][s]=dict(n=int(len(g)),hit=float(g.sel_hit.mean()),fair=float(g.sel_fair.mean()),
                                          roi_pre=float((g.sel_hit-g.sel_ask).sum()/g.sel_ask.sum()),
                                          dates=int(g.date.nunique()))
# shadow maker data audit
sh=pd.read_parquet(ROOT/"research/freebuff_runs/gh031_work/input_clean/shadow_sim.parquet")
print("\nshadow_sim sports", sh.sport.value_counts().to_dict(), "dates", sh.slate_date.min(), sh.slate_date.max())
def ks(o):
    if isinstance(o,dict): return {str(k): ks(v) for k,v in o.items()}
    if isinstance(o,list): return [ks(v) for v in o]
    return o
out=ks(dict(
 audit_snapshot_structure=ns.groupby(["season","n_snap"]).size().unstack(fill_value=0).to_dict(),
 triple_seasons=triple.groupby("season").agg(events=("event_id","nunique"),players=("player","nunique")).to_dict(),
 sequences_by_season_signal=seq.groupby(["season","signal"]).size().unstack(fill_value=0).to_dict() if len(seq) else {},
 matched_outcomes=m.assign(matched=m.over_hit.notna()).groupby("season").matched.agg(["sum","count"]).to_dict(),
 descriptive=desc,
 shadow_sim_sports=sh.sport.value_counts().to_dict(), shadow_sim_dates=[str(sh.slate_date.min()),str(sh.slate_date.max())],
 shadow_sim_nfl_rows=int((sh.sport=="NFL").sum()),
 verdict_note="Multi-season pre-tip move persistence requires pre-tip multi-snapshot events in at least two seasons for the same market. Triple-snapshot NFL receiving-yard events exist only in "+str(seq.groupby('season').size().to_dict() if len(seq) else {})+" ; 2023-24 has no triple snapshots, 2024-25 has only 22 sequences (2 signal), and 2026-27 is absent from prop_lines. Shadow maker data has no NFL rows, so no fill-conditional NFL maker simulation / maker-ROI claim is made (G3)."
))
json.dump(out,open(ROOT/"research/freebuff_runs/fbq1001_work/h3_nfl_receiving.json","w"),indent=2,default=str)
print("\nDESC:",json.dumps(desc,indent=1,default=str))
print("\nNOTE:",out["verdict_note"])
