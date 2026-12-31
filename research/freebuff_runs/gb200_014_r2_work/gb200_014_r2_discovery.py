#!/usr/bin/env python3
"""GB200-014 refill pass 2 (file suffix r2) - NHL sub-markets, discovery ONLY.

14 NEW variants not in GB200-014 413-variant ledger nor R1 8 variants.
Discovery = real_distinct_legs NHL price .80-.95 & is_holdout==0, PLUS
kalshi_legs_85_95 NHL ask .85-.95 (source ends 2026-12-26, no holdout).
Holdout rows are dropped before any variant statistic is computed.
Freezes rules to frozen_rules.json. Read-only inputs. Small output only.
"""
import json, math, os
import numpy as np, pandas as pd
from scipy.stats import norm

BASE = "/workspace/master-betting/research/freebuff_runs/gb200_014_r2_work"
SRC = "/workspace/master-betting/research/gb200_zero_miss/inputs/real_distinct_legs.parquet"
KSRC = "/workspace/master-betting/research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz"
LEDGER = "/workspace/master-betting/research/freebuff_runs/gb200_014_work/variant_ledger.csv"
R1RES = "/workspace/master-betting/research/freebuff_runs/gb200_014_r1_work/results.json"
FOLD_CUTS_REAL = ["2026-11-21", "2026-12-08"]
FOLD_CUTS_KALSHI = ["2026-11-14", "2026-12-03"]

def cr_p(hit, price, g):
    x = hit.astype(float) - price.astype(float)
    u = x.groupby(g).sum()
    denom = math.sqrt(float((u**2).sum()))
    if denom <= 0: return 0.0, 1.0
    z = float(u.sum()) / denom
    return round(z,3), round(float(2*norm.sf(abs(z))),4)

def cell(hit, price, g, dates):
    n = len(hit)
    if n == 0:
        return {"n":0,"hits":0,"hit":None,"price":None,"edge":None,"z":None,"p":None,"games":0,"dates":[]}
    x = hit.astype(float) - price.astype(float)
    z,p = cr_p(hit, price, g)
    return {"n":int(n),"hits":int(hit.sum()),"hit":round(float(hit.mean()),4),
            "price":round(float(price.mean()),4),"edge":round(float(x.mean()),4),
            "z":z,"p":p,"games":int(pd.Series(g).nunique()),
            "dates":sorted(pd.Series(dates).astype(str).unique().tolist())}

def folds(hit, price, g, dates, cuts):
    sub = pd.DataFrame({"hit":hit.values,"price":price.values,"g":np.asarray(g),"d":np.asarray(dates).astype(str)})
    rows=[]; signs=[]
    bounds=[(None,cuts[0]),(cuts[0],cuts[1]),(cuts[1],None)]
    for lo,hi in bounds:
        m=pd.Series(True,index=sub.index)
        if lo is not None: m &= sub["d"]>lo
        if hi is not None: m &= sub["d"]<=hi
        sg=sub[m]
        if len(sg)<8 or sg["g"].nunique()<3:
            rows.append({"n":int(len(sg)),"games":int(sg["g"].nunique()),"edge":None}); continue
        e=float((sg["hit"]-sg["price"]).mean())
        rows.append({"n":int(len(sg)),"games":int(sg["g"].nunique()),"edge":round(e,4)})
        signs.append(1 if e>0 else (-1 if e<0 else 0))
    same = signs if signs else []
    stable = len(same)>=2 and len(set(same))==1 and same[0]!=0
    return {"folds":rows,"valid":len(same),"same_sign":int(sum(1 for s in same if s==same[0])) if same else 0,
            "stable":bool(stable)}

def bh_flags(pvals, q=0.10):
    idx=[i for i,p in enumerate(pvals) if p is not None]
    m=len(idx); flags=[False]*len(pvals)
    for rank,i in enumerate(sorted(idx, key=lambda i:pvals[i]), start=1):
        if pvals[i] <= (rank/m)*q: flags[i]=True
    return flags, m

def main():
    os.makedirs(BASE, exist_ok=True)
    cols=['sport','mtype','mtype2','side','series','price','model_p','game_key','placed_date','start','market_ticker','hit','is_holdout','n_tickets']
    df=pd.read_parquet(SRC, columns=cols)
    df=df[(df.sport=='nhl')&(df.price>=0.80)&(df.price<=0.95)].copy()
    ho_n=int((df.is_holdout==1).sum())  # count only, for cut metadata; rows dropped next
    disc=df[df.is_holdout==0].copy()    # discovery only from here
    disc['tail_num']=disc.market_ticker.str.rsplit('-',n=1).str[-1].str.extract(r'(\d+)$')[0].astype(float)
    start_et=pd.to_datetime(disc.start, utc=True).dt.tz_convert('America/New_York')
    disc['start_et_hour']=start_et.dt.hour; disc['start_et_dow']=start_et.dt.dayofweek
    cut_ok = bool((df[df.is_holdout==1].placed_date.astype(str)>="2026-12-28").all() and (disc.placed_date.astype(str)<"2026-12-28").all())

    real_variants=[
      ("mtype2=spread (non-alt)", lambda d: d.mtype2=='spread'),
      ("mtype=team_total", lambda d: d.mtype=='team_total'),
      ("mtype=spread & tail_num>=3", lambda d: (d.mtype=='spread')&(d.tail_num>=3)),
      ("n_tickets>=4", lambda d: d.n_tickets>=4),
      ("n_tickets==1 & price>=0.90", lambda d: (d.n_tickets==1)&(d.price>=0.90)),
      ("price==0.95", lambda d: d.price==0.95),
      ("price==0.80", lambda d: d.price==0.80),
      ("start_ET_hour<17", lambda d: d.start_et_hour<17),
      ("start_ET_weekend(Sat/Sun)", lambda d: d.start_et_dow.isin([5,6])),
      ("model_p-price<=-0.10 (model-only)", lambda d: d.model_p.notna()&((d.model_p-d.price)<=-0.10)),
      ("mtype=prop_goal & tail_num==2", lambda d: (d.mtype=='prop_goal')&(d.tail_num==2)),
      ("mtype=total & side=no & price>=0.90", lambda d: (d.mtype=='total')&(d.side=='no')&(d.price>=0.90)),
      ("side=yes & price 0.83-0.86", lambda d: (d.side=='yes')&(d.price>=0.83)&(d.price<=0.86)),
    ]
    results=[]
    for name,fn in real_variants:
        sub=disc[fn(disc)]
        c=cell(sub.hit, sub.price, sub.game_key, sub.placed_date)
        f=folds(sub.hit, sub.price, sub.game_key, sub.placed_date, FOLD_CUTS_REAL)
        results.append({"id":f"R{len(results)+1:02d}","source":"real_distinct","rule":name,
                        "discovery":c,"folds":f})
    # kalshi universe variant (separate source, never pooled)
    k=pd.read_csv(KSRC)
    k=k[(k.sport=='NHL')&(k.ask>=0.85)&(k.ask<=0.95)].copy()
    ksub=k[(k.stat_family=='Spread')&(k.side=='no')&(k.ask>=0.90)]
    kc=cell(ksub.outcome_hit, ksub.ask, ksub.game, ksub.date)
    kf=folds(ksub.outcome_hit, ksub.ask, ksub.game, ksub.date, FOLD_CUTS_KALSHI)
    results.append({"id":"K01","source":"kalshi_universe","rule":"stat_family=Spread & side=no & ask>=0.90",
                    "discovery":kc,"folds":kf})
    k_meta={"n":int(len(k)),"games":int(k.game.nunique()),"date_min":str(k.date.min()),"date_max":str(k.date.max())}

    # novelty check vs prior ledger rule strings
    prior_rules=set()
    if os.path.exists(LEDGER):
        prior_rules=set(pd.read_csv(LEDGER, usecols=['rule']).rule.astype(str))
    r1_labels={"prop_goal & side=no","prop_goal & side=yes","moneyline & band .80-.95",
               "mtype2=alt_spread & band .80-.95","price .89-.92 & cal_p - price >= .03",
               "lead_h 0-1h & price .90-.95","rest_days >= 3 & price .90-.95","opp_b2b & side=no & price .89-.95"}
    for r in results:
        r["in_prior_413_ledger"]=bool(r["rule"] in prior_rules)
        r["in_r1_8"]=bool(r["rule"] in r1_labels)

    # BH/Bonferroni new family
    pvals=[r["discovery"]["p"] for r in results]
    bh,m=bh_flags(pvals)
    for r,b in zip(results,bh):
        r["bh_q10_new14"]=bool(b)
        r["bonf_new14"]=bool(r["discovery"]["p"] is not None and m and r["discovery"]["p"]<=0.05/m)
    # global BH: 413 ledger p + R1 8 p + new 14 p
    gp=[]
    if os.path.exists(LEDGER):
        gp+=pd.read_csv(LEDGER, usecols=['p_two_sided']).p_two_sided.dropna().astype(float).tolist()
    if os.path.exists(R1RES):
        r1=json.load(open(R1RES))
        gp+=[v["discovery"]["p"] for v in r1.get("new_variants",[]) if v["discovery"].get("p") is not None]
    allp=gp+[p for p in pvals if p is not None]
    gflags,gm=bh_flags(allp)
    new_global=gflags[len(gp):]
    for r,b in zip(results,new_global):
        r["bh_q10_global435"]=bool(b)
        r["bonf_global435"]=bool(r["discovery"]["p"] is not None and r["discovery"]["p"]<=0.05/gm)

    out={"lane":"GB200-014-R1 refill2 (r2)","sport":"nhl",
         "discovery_real_n":int(len(disc)),"discovery_real_games":int(disc.game_key.nunique()),
         "discovery_real_dates":[str(disc.placed_date.min()),str(disc.placed_date.max())],
         "holdout_row_count_only":ho_n,"holdout_cut_verified":cut_ok,
         "kalshi_universe":k_meta,
         "new_family_m":m,"global_m":gm,"global_prior_count":len(gp),
         "new_family_smallest_p":min([p for p in pvals if p is not None], default=None),
         "global_smallest_p":min(allp) if allp else None,
         "variants":results}
    json.dump(out, open(os.path.join(BASE,"discovery_results.json"),"w"), indent=1)
    frozen={"variants":[{"id":r["id"],"source":r["source"],"rule":r["rule"]} for r in results],
            "fold_cuts_real":FOLD_CUTS_REAL,"fold_cuts_kalshi":FOLD_CUTS_KALSHI,
            "verdict_rule":"CONFIRMED iff disc BH(new14) or Bonf(new14) AND fold stable (>=2 valid same sign) AND holdout n>=10 & games>=5 AND same edge sign AND holdout p<=0.10; NOT CONFIRMED iff holdout n>=10 & games>=5 but disc fails or sign flips; else INCONCLUSIVE"}
    json.dump(frozen, open(os.path.join(BASE,"frozen_rules.json"),"w"), indent=1)
    # ledger jsonl for new variants
    with open(os.path.join(BASE,"multiple_testing_ledger_r2.jsonl"),"w") as fh:
        for r in results:
            fh.write(json.dumps({"id":r["id"],"source":r["source"],"rule":r["rule"],
                "p":r["discovery"]["p"],"n":r["discovery"]["n"],"games":r["discovery"]["games"],
                "bh_q10_new14":r["bh_q10_new14"],"bonf_new14":r["bonf_new14"],
                "bh_q10_global":r["bh_q10_global435"],"bonf_global":r["bonf_global435"]})+"\n")
    print(json.dumps({"disc_n":len(disc),"games":int(disc.game_key.nunique()),"cut_ok":cut_ok,
      "kalshi":k_meta,"m_new":m,"m_global":gm,
      "rows":[(r["id"],r["rule"],r["discovery"]["n"],r["discovery"]["hit"],r["discovery"]["price"],
               r["discovery"]["edge"],r["discovery"]["p"],r["folds"]["valid"],r["folds"]["stable"],
               r["in_prior_413_ledger"],r["in_r1_8"]) for r in results]}, indent=1))

if __name__=="__main__": main()
