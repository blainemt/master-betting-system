#!/usr/bin/env python3
"""Round 578 metadata-only preflight on the 2026-27 NBA props sharp tape.
No outcome/box-score join here."""
import json, glob
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
TAPE = f"{ROOT}/research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet"
MAIN = ["player_points", "player_rebounds", "player_assists", "player_threes"]

s = pd.read_parquet(TAPE, columns=["sport","kind","market","player","point","snapshot_ts",
                                    "commence_time","bookmaker","price","outcome","event_id",
                                    "home_team","away_team"])
n = s[(s["sport"]=="nba") & (s["market"].isin(MAIN)) & (s["kind"].isin(["close","open"]))].copy()

def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    out = np.where(p < 0, -p/(100.0-p), 100.0/(p+100.0))
    return out

n["imp"] = imp(n["price"])
# per book pair over/under at event,player,market,point,kind
piv = (n.pivot_table(index=["event_id","player","market","point","kind","bookmaker"],
                     columns="outcome", values="imp", aggfunc="mean").reset_index())
piv = piv.dropna(subset=["Over","Under"])
piv["p_over"] = piv["Over"]/(piv["Over"]+piv["Under"])

def main_point(df):
    g = df.groupby(["event_id","player","market","point"]).agg(
        nbooks=("bookmaker","nunique"), nrows=("bookmaker","size")).reset_index()
    g = g.sort_values(["event_id","player","market","nbooks","nrows","point"],
                      ascending=[True,True,True,False,False,True])
    top = g.groupby(["event_id","player","market"]).head(1).copy()
    # tie count: how many points share max nbooks
    maxb = g.groupby(["event_id","player","market"])["nbooks"].transform("max")
    tie = g[g["nbooks"]==maxb].groupby(["event_id","player","market"]).size()
    return top, tie

close_mp, tie_c = main_point(piv[piv["kind"]=="close"])
print("close book-pairs rows", len(piv[piv.kind=='close']), "lines (e,p,m,pnt)", len(piv[piv.kind=='close'].groupby(['event_id','player','market','point'])))
print("close modal lines", len(close_mp), "ties among points", tie_c.value_counts().to_dict())

out = {}
out["close_main_lines"] = int(len(close_mp))
out["close_main_lines_by_market"] = close_mp["market"].value_counts().to_dict()
out["main_point_nbooks_dist"] = close_mp["nbooks"].value_counts().sort_index().to_dict()
out["main_point_nbooks_ge2"] = int((close_mp["nbooks"]>=2).sum())
out["main_point_nbooks_ge3"] = int((close_mp["nbooks"]>=3).sum())

# consensus + dispersion at close main point
cm = close_mp.merge(piv[piv["kind"]=="close"], on=["event_id","player","market","point"], how="left")
agg = cm.groupby(["event_id","player","market","point"]).agg(
    nv_over=("p_over","median"), disp=("p_over", lambda x: x.std(ddof=1) if len(x)>=2 else np.nan),
    rng=("p_over", lambda x: x.max()-x.min() if len(x)>=2 else np.nan),
    nbooks=("bookmaker","nunique")).reset_index()
print("consensus lines", len(agg), "disp nonnull", agg.disp.notna().sum(), "disp stats", agg.disp.describe().to_dict())
print("nv_over stats", agg.nv_over.describe().to_dict())
print("disp quantiles", agg.disp.quantile([0.5,0.75,0.9,0.99]).to_dict())

# open
open_mp, tie_o = main_point(piv[piv["kind"]=="open"])
print("open modal lines", len(open_mp), "ties", tie_o.value_counts().to_dict())
om = open_mp.merge(piv[piv["kind"]=="open"], on=["event_id","player","market","point"], how="left")
oagg = om.groupby(["event_id","player","market","point"]).agg(
    open_nv=("p_over","median"), open_nbooks=("bookmaker","nunique")).reset_index()
j = agg.merge(oagg, on=["event_id","player","market","point"], how="left")
print("lines with same-point open", j.open_nv.notna().sum())
# line move
j2 = agg.merge(open_mp[["event_id","player","market","point"]].rename(columns={"point":"open_point"}),
               on=["event_id","player","market"], how="left")
print("lines with any open point", j2.open_point.notna().sum())
j2["line_move"] = j2["point"] - j2["open_point"]
print("line_move nonzero", (j2["line_move"].fillna(0)!=0).sum(), "zero", (j2["line_move"]==0).sum(), "missing", j2["line_move"].isna().sum())

# game mapping metadata (no stats)
ng = pd.read_parquet(f"{ROOT}/research/runpod_gpu/batch14_build/data/nba_games.parquet")
ng26 = ng[ng["date"]>="2026-12-15"].copy()
ev = s[(s["sport"]=="nba") & (s["market"].isin(MAIN)) & (s["kind"]=="close")].groupby("event_id").agg(
    commence=("commence_time","first"), home=("home_team","first"), away=("away_team","first")).reset_index()
TM = {'Atlanta Hawks':'ATL','Boston Celtics':'BOS','Brooklyn Nets':'BKN','Charlotte Hornets':'CHA','Chicago Bulls':'CHI','Cleveland Cavaliers':'CLE','Dallas Mavericks':'DAL','Denver Nuggets':'DEN','Detroit Pistons':'DET','Golden State Warriors':'GS','Houston Rockets':'HOU','Indiana Pacers':'IND','Los Angeles Clippers':'LAC','Los Angeles Lakers':'LAL','Memphis Grizzlies':'MEM','Miami Heat':'MIA','Milwaukee Bucks':'MIL','Minnesota Timberwolves':'MIN','New Orleans Pelicans':'NO','New York Knicks':'NY','Oklahoma City Thunder':'OKC','Orlando Magic':'ORL','Philadelphia 76ers':'PHI','Phoenix Suns':'PHX','Portland Trail Blazers':'POR','Sacramento Kings':'SAC','San Antonio Spurs':'SA','Toronto Raptors':'TOR','Utah Jazz':'UTAH','Washington Wizards':'WSH'}
ev["home_ab"]=ev.home.map(TM); ev["away_ab"]=ev.away.map(TM)
matched=0; amb=0; unm=0; deltas=[]
for r in ev.itertuples():
    mm = ng26[(ng26["home"]==r.home_ab) & (ng26["away"]==r.away_ab)]
    if len(mm)==0:
        unm+=1; continue
    if len(mm)>1:
        # nearest start_utc
        mm = mm.assign(dt=(pd.to_datetime(mm["start_utc"], utc=True)-pd.to_datetime(r.commence, utc=True)).abs())
        mm = mm.sort_values("dt")
        if mm.iloc[1]["dt"] < pd.Timedelta(days=2): amb+=1
    matched+=1
    deltas.append((pd.to_datetime(mm.iloc[0]["start_utc"], utc=True)-pd.to_datetime(r.commence, utc=True)).total_seconds()/60.0)
print("events", len(ev), "matched", matched, "unmatched", unm, "ambiguous(<2d)", amb)
print("commence-start_utc minutes stats", pd.Series(deltas).describe().to_dict())
# dates (PT) of events
ev["pt_date"] = (pd.to_datetime(ev["commence"]) - pd.Timedelta(hours=8)).dt.strftime("%Y-%m-%d")
print("events per PT date", ev["pt_date"].value_counts().sort_index().to_dict())
out["events"]=int(len(ev)); out["matched_games"]=int(matched)
out["pt_date_counts"]=ev["pt_date"].value_counts().sort_index().to_dict()
out["commence_minus_start_min"]=pd.Series(deltas).describe().to_dict()
out["open_same_point_lines"]=int(j.open_nv.notna().sum())
out["line_move_any_open"]=int(j2.open_point.notna().sum())
out["line_move_nonzero"]=int((j2["line_move"].fillna(0)!=0).sum())
out["disp_quantiles"]=agg.disp.quantile([0.5,0.75,0.9,0.99]).to_dict()
out["nv_over_quantiles"]=agg.nv_over.quantile([0.01,0.1,0.5,0.9,0.99]).to_dict()
out["line_points_are_half"]=float((close_mp["point"]%1==0.5).mean())
out["main_point_zero_int"]=int((close_mp["point"]%1==0).sum())
json.dump(out, open(f"{ROOT}/research/model_continuous/round_578/preflight_578.json","w"), indent=2, default=float)
print(json.dumps(out, indent=2, default=float))
