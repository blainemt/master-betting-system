#!/usr/bin/env python3
"""GB200-014 refill2: score FROZEN rules once on holdout (is_holdout==1)."""
import json, math, os
import pandas as pd
from scipy.stats import norm
BASE="/workspace/master-betting/research/freebuff_runs/gb200_014_r2_work"
SRC="/workspace/master-betting/research/gb200_zero_miss/inputs/real_distinct_legs.parquet"

def cr_p(hit, price, g):
    x=hit.astype(float)-price.astype(float); u=x.groupby(g).sum()
    d=math.sqrt(float((u**2).sum()))
    if d<=0: return 0.0,1.0
    z=float(u.sum())/d; return round(z,3), round(float(2*norm.sf(abs(z))),4)

def cell(sub):
    n=len(sub)
    if n==0: return {"n":0,"hits":0,"hit":None,"price":None,"edge":None,"z":None,"p":None,"games":0}
    z,p=cr_p(sub.hit, sub.price, sub.game_key)
    return {"n":int(n),"hits":int(sub.hit.sum()),"hit":round(float(sub.hit.mean()),4),
            "price":round(float(sub.price.mean()),4),"edge":round(float((sub.hit-sub.price).mean()),4),
            "z":z,"p":p,"games":int(sub.game_key.nunique())}

def verdict(disc, ho, stable, bh_pass):
    if disc["n"]<10: return "INCONCLUSIVE"
    ho_ok = ho["n"]>=10 and ho["games"]>=5
    if not ho_ok: return "INCONCLUSIVE"
    same = (disc["edge"] is not None and ho["edge"] is not None and disc["edge"]!=0 and ho["edge"]!=0
            and ((disc["edge"]>0)==(ho["edge"]>0)))
    if stable and bh_pass and same and ho["p"] is not None and ho["p"]<=0.10: return "CONFIRMED"
    if (not (stable and bh_pass)) or (not same): return "NOT CONFIRMED"
    return "INCONCLUSIVE"

def main():
    frozen=json.load(open(os.path.join(BASE,"frozen_rules.json")))
    disc=json.load(open(os.path.join(BASE,"discovery_results.json")))
    dmap={v["id"]:v for v in disc["variants"]}
    cols=['sport','mtype','mtype2','side','price','model_p','game_key','placed_date','start','market_ticker','hit','is_holdout','n_tickets']
    df=pd.read_parquet(SRC, columns=cols)
    ho=df[(df.sport=='nhl')&(df.price>=0.80)&(df.price<=0.95)&(df.is_holdout==1)].copy()
    ho['tail_num']=ho.market_ticker.str.rsplit('-',n=1).str[-1].str.extract(r'(\d+)$')[0].astype(float)
    se=pd.to_datetime(ho.start, utc=True).dt.tz_convert('America/New_York')
    ho['start_et_hour']=se.dt.hour; ho['start_et_dow']=se.dt.dayofweek

    preds={
      "R01": lambda d: d.mtype2=='spread',
      "R02": lambda d: d.mtype=='team_total',
      "R03": lambda d: (d.mtype=='spread')&(d.tail_num>=3),
      "R04": lambda d: d.n_tickets>=4,
      "R05": lambda d: (d.n_tickets==1)&(d.price>=0.90),
      "R06": lambda d: d.price==0.95,
      "R07": lambda d: d.price==0.80,
      "R08": lambda d: d.start_et_hour<17,
      "R09": lambda d: d.start_et_dow.isin([5,6]),
      "R10": lambda d: d.model_p.notna()&((d.model_p-d.price)<=-0.10),
      "R11": lambda d: (d.mtype=='prop_goal')&(d.tail_num==2),
      "R12": lambda d: (d.mtype=='total')&(d.side=='no')&(d.price>=0.90),
      "R13": lambda d: (d.side=='yes')&(d.price>=0.83)&(d.price<=0.86),
    }
    out=[]
    for fv in frozen["variants"]:
        vid=fv["id"]; d=dmap[vid]
        if fv["source"]=="kalshi_universe":
            h={"n":0,"hits":0,"hit":None,"price":None,"edge":None,"z":None,"p":None,"games":0,
               "note":"kalshi universe source ends 2026-12-26 (pre-holdout); 0 holdout rows by coverage"}
        else:
            h=cell(ho[preds[vid](ho)])
        bh=bool(d["bh_q10_new14"] or d["bonf_new14"])
        v=verdict(d["discovery"], h, d["folds"]["stable"], bh)
        out.append({"id":vid,"rule":fv["rule"],"source":fv["source"],"discovery":d["discovery"],
                    "folds":d["folds"],"bh_new14":d["bh_q10_new14"],"bonf_new14":d["bonf_new14"],
                    "bh_global":d["bh_q10_global435"],"holdout":h,"verdict":v})
    res={"holdout_n_total":int(len(ho)),"holdout_games":int(ho.game_key.nunique()),
         "holdout_dates":sorted(ho.placed_date.astype(str).unique().tolist()),"results":out}
    json.dump(res, open(os.path.join(BASE,"holdout_results.json"),"w"), indent=1)
    print(json.dumps(res, indent=1))

if __name__=="__main__": main()
