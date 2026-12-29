#!/usr/bin/env python3
"""CoS-095B expanding walk-forward evaluation. Offline research only."""
import os, sys, gc, json, re, math, subprocess, collections
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import t as student_t

BASE="/workspace/master-betting"
OUT=os.path.dirname(os.path.abspath(__file__))
CACHE=os.path.join(OUT,"cache")
sys.path.insert(0,OUT)
from build_nba_impact_priors import norm_name,nt

B=1000
SEED=20261226
ET=ZoneInfo("America/New_York")

def clip(p): return np.clip(np.asarray(p,dtype=float),1e-6,1-1e-6)
def logit(p):
    p=clip(p); return np.log(p/(1-p))
def sigmoid(z): return 1/(1+np.exp(-np.clip(z,-35,35)))
def fee(p):
    p=np.asarray(p,dtype=float)
    # Remove only floating-point noise below an exact integer cent.
    return np.ceil(np.round(0.07*p*(1-p)*100,10))/100

def fit(train,test,cols):
    """Fixed L2 logistic model; all preprocessing learned on earlier training seasons."""
    def matrix(d):
        z=logit(d.market.to_numpy())[:,None]
        if cols:
            z=np.column_stack([z,d[cols].to_numpy(dtype=float)])
        return z
    X=matrix(train); Z=matrix(test)
    mu=X.mean(axis=0); sd=X.std(axis=0); sd[sd<1e-9]=1
    X=(X-mu)/sd; Z=(Z-mu)/sd
    X=np.column_stack([np.ones(len(X)),X]); Z=np.column_stack([np.ones(len(Z)),Z])
    y=train.y.to_numpy(float)
    # Market coefficient is weakly penalized; feature coefficients more strongly.
    pen=np.full(X.shape[1],30.0); pen[0]=1e-6; pen[1]=1.0
    def fun(w):
        z=X@w
        loss=np.sum(np.logaddexp(0,z)-y*z)+0.5*np.sum(pen*w*w)
        grad=X.T@(sigmoid(z)-y)+pen*w
        return loss,grad
    w0=np.zeros(X.shape[1])
    res=minimize(fun,w0,jac=True,method="L-BFGS-B",options={"maxiter":200,"ftol":1e-10})
    if not res.success and not np.all(np.isfinite(res.x)):
        raise RuntimeError(res.message)
    return sigmoid(Z@res.x),dict(zip(["intercept","market"]+list(cols),[float(v) for v in res.x]))

def walk(train_all,test_sets,cols,label):
    outputs=[]; folds=[]
    for season,test in test_sets:
        tr=train_all[train_all.season<season]
        if len(tr)==0 or len(test)==0: continue
        assert tr.slate_date.max()<test.slate_date.min(),(label,season)
        assert not set(tr.gid)&set(test.gid)
        pb,_=fit(tr,test,[])
        pm,coef=fit(tr,test,cols)
        o=test.copy()
        o["p_base"]=pb; o["p_model"]=pm
        outputs.append(o)
        folds.append(dict(test=label,season=int(season),train_rows=int(len(tr)),test_rows=int(len(test)),
                          train_end=str(tr.slate_date.max()),test_start=str(test.slate_date.min()),
                          test_end=str(test.slate_date.max()),coefficients=coef))
    return (pd.concat(outputs,ignore_index=True) if outputs else pd.DataFrame()),folds

def boot_indices(clusters,seed=SEED):
    codes,uni=pd.factorize(pd.Series(clusters).astype(str),sort=True)
    n=len(uni)
    rng=np.random.default_rng(seed)
    # Multinomial weights equal resampling clusters with replacement.
    w=rng.multinomial(n,np.full(n,1/n),size=B).astype(np.float32)
    return codes,n,w

def summarize_boot(values,codes,n,w,denom=None):
    s=np.bincount(codes,weights=values,minlength=n)
    d=np.bincount(codes,weights=np.ones(len(values)) if denom is None else denom,minlength=n)
    bs=(w@s)/(w@d)
    est=float(s.sum()/d.sum())
    lo,hi=np.quantile(bs,[.025,.975])
    # Two-sided centered bootstrap test of zero.
    centered=bs-est
    p=(1+np.sum(np.abs(centered)>=abs(est)))/(B+1)
    return dict(estimate=est,ci95=[float(lo),float(hi)],p=float(p))

def calibration(p,y):
    rows=[]; ece=0.
    for lo in np.arange(0,1,.1):
        hi=lo+.1
        m=(p>=lo)&((p<hi) if hi<.999 else (p<=1))
        if m.any():
            a=float(p[m].mean()); b=float(y[m].mean()); n=int(m.sum())
            ece+=n/len(p)*abs(a-b)
            rows.append(dict(lo=round(float(lo),1),hi=round(float(hi),1),n=n,pred=a,actual=b))
    return dict(ece=float(ece),bands=rows)

def roi(d,mask,codes=None):
    sub=d.loc[mask]
    if len(sub)==0:
        return dict(n=0,profit_dollars=0.0,cost_dollars=0.0,roi=None)
    ask=sub.ask.to_numpy(float); y=sub.y.to_numpy(float)
    cost=ask+fee(ask); profit=y-cost
    c,n,w=boot_indices(sub.gid)
    r=summarize_boot(profit,c,n,w,cost)
    c2,n2,w2=boot_indices(sub.slate_date)
    rd=summarize_boot(profit,c2,n2,w2,cost)
    return dict(n=int(len(sub)),games=int(n),hit_rate=float(y.mean()),mean_ask=float(ask.mean()),
                cost_dollars=float(cost.sum()),profit_dollars=float(profit.sum()),
                roi=r,roi_date_clustered=rd)

def evaluate(d,real_ask=False):
    if len(d)==0: return dict(n=0)
    y=d.y.to_numpy(float); a=clip(d.p_base); b=clip(d.p_model); m=clip(d.market)
    db=(b-y)**2-(a-y)**2
    la=-(y*np.log(a)+(1-y)*np.log(1-a)); lb=-(y*np.log(b)+(1-y)*np.log(1-b))
    dl=lb-la
    c,n,w=boot_indices(d.gid)
    c2,n2,w2=boot_indices(d.slate_date)
    res=dict(n=int(len(d)),games=int(n),dates=int(n2),hit_rate=float(y.mean()),
             brier_raw_market=float(np.mean((m-y)**2)),
             brier_base=float(np.mean((a-y)**2)),brier_model=float(np.mean((b-y)**2)),
             logloss_base=float(la.mean()),logloss_model=float(lb.mean()),
             delta_brier=summarize_boot(db,c,n,w),delta_logloss=summarize_boot(dl,c,n,w),
             delta_brier_date=summarize_boot(db,c2,n2,w2),delta_logloss_date=summarize_boot(dl,c2,n2,w2),
             calibration_base=calibration(a,y),calibration_model=calibration(b,y))
    if real_ask:
        ask=d.ask.to_numpy(float)
        valid=np.isfinite(ask)&(ask>0)&(ask<1)
        cost=ask+fee(ask)
        res["roi_selected"]=roi(d,valid&(b>cost))
        res["roi_base_selected"]=roi(d,valid&(a>cost))
        res["roi_all_real_asks"]=roi(d,valid)
    else:
        res["roi_selected"]=None
        res["roi_note"]="Not computed: no real ask prices for this cohort."
    return res

def adjust(results):
    tests=[]
    for name,r in results.items():
        if not r.get("n"): continue
        for k in ("delta_brier","delta_logloss"):
            tests.append((name,k,r[k]))
        for k in ("roi_selected","roi_all_real_asks"):
            if r.get(k) and r[k].get("roi"):
                tests.append((name,k,r[k]["roi"]))
    m=len(tests)
    if not m: return 0
    p=np.array([x[2]["p"] for x in tests])
    order=np.argsort(p)
    bh=np.empty(m); holm=np.empty(m)
    prev=1.
    for rank in range(m-1,-1,-1):
        i=order[rank]; prev=min(prev,p[i]*m/(rank+1)); bh[i]=prev
    running=0.
    for rank,i in enumerate(order):
        running=max(running,(m-rank)*p[i]); holm[i]=min(1.,running)
    for j,(_,_,obj) in enumerate(tests):
        obj["bh_q"]=float(bh[j]); obj["holm_p"]=float(holm[j])
    return m

GAME_F=["f_impact","f_vacated","f_ng_net","f_efg","f_tov","f_orb","f_ft","f_rim","f_3pt","f_phys_size","f_phys_rim"]
PROP_F=["s_obpm","s_dbpm","s_season","s_trend","s_min","s_ng_net","s_onoff","s_rim","s_3pt",
        "s_team","s_share","s_vacated","s_phys_size","s_phys_rim","s_phys_oreb","s_phys_contact","is_yes"]

def load_features():
    p=pd.read_parquet(f"{OUT}/nba_impact_priors.parquet")
    t=pd.read_parquet(f"{OUT}/nba_team_impact_priors.parquet")
    g=pd.read_parquet(f"{CACHE}/games.parquet")
    for d in (p,t,g): d["gid"]=d.gid.astype(str)
    p["pid"]=p.pid.astype(str)
    return p,t,g

def game_table(p,t,g):
    t=t.copy()
    t["f_impact"]=t.imp_nba_net_impact_diff
    t["f_vacated"]=t.imp_nba_opp_vacated_impact_prevg-t.imp_nba_vacated_impact_prevg
    for dest,src in [("f_ng_net","net_rtg"),("f_efg","efg_diff"),("f_tov","tov_diff"),("f_orb","orb_diff"),
                     ("f_ft","ft_diff"),("f_rim","rim_diff"),("f_3pt","3pt_diff")]:
        t[dest]=t["imp_nba_diff_ng_"+src]

    # Team physicality uses only prior player features; weight by prior expected minutes.
    q=p[["gid","team","imp_nba_min_ewm","imp_nba_phys_size_vs_opp_fc","imp_nba_phys_rim_x_soft_rim"]].copy()
    w=q.imp_nba_min_ewm.clip(lower=1)
    q["w"]=w
    q["a"]=w*q.imp_nba_phys_size_vs_opp_fc
    q["b"]=w*q.imp_nba_phys_rim_x_soft_rim
    agg=q.groupby(["gid","team"],as_index=False)[["w","a","b"]].sum()
    agg["phys_size"]=agg.a/agg.w; agg["phys_rim"]=agg.b/agg.w
    t=t.merge(agg[["gid","team","phys_size","phys_rim"]],on=["gid","team"],how="left",validate="one_to_one")
    o=agg[["gid","team","phys_rim"]].rename(columns={"gid":"gid","team":"opp","phys_rim":"opp_phys_rim"})
    t=t.merge(o,on=["gid","opp"],how="left",validate="one_to_one")
    t["f_phys_size"]=t.phys_size.fillna(0)
    t["f_phys_rim"]=(t.phys_rim-t.opp_phys_rim).fillna(0)
    return t

def oriented(df,sign):
    out=df.copy()
    for c in GAME_F: out[c]=out[c].to_numpy()*sign
    return out

def build_games(t,g):
    g=g[g.is_pretip==0].copy()
    h=t[t.is_home==1].copy()
    d=h.merge(g[["gid","hs","aws","spread_home","p_home"]],on="gid",how="inner",validate="one_to_one")
    d["margin"]=d.hs-d.aws
    ml=d[d.p_home.notna()].copy()
    ml["market"]=ml.p_home; ml["y"]=(ml.margin>0).astype(float)

    sp=d[d.spread_home.notna()].copy()
    spread=sp[(sp.margin+sp.spread_home)!=0].copy()
    spread["market"]=0.5
    spread["y"]=(spread.margin+spread.spread_home>0).astype(float)

    fav=sp[sp.spread_home!=0].copy()
    home_fav=fav.spread_home<0
    fav=oriented(fav,np.where(home_fav,1.,-1.))
    fav["fav_team"]=np.where(home_fav,fav.team,fav.opp)
    fav["fav_margin"]=np.where(home_fav,fav.margin,-fav.margin)
    fav["fav_expected"]=fav.spread_home.abs()
    cushions=[]
    # Student-t scaled to SD 13.7; derived from closing spread, not a quoted alt-spread price.
    scale=13.7/math.sqrt(7/5)
    for k in (5.5,7.5,9.5,11.5,13.5):
        c=fav.copy()
        c["cushion"]=k
        c["market"]=student_t.cdf((c.fav_expected+k)/scale,df=7)
        c["y"]=(c.fav_margin+k>0).astype(float)
        cushions.append(c)
    return {"ml":ml,"spread":spread,"cushion":pd.concat(cushions,ignore_index=True)}

def prop_features(d):
    d=d.copy()
    sign=np.where(d.side.str.upper()=="YES",1.,-1.)
    mapping={
      "s_obpm":"imp_nba_obpm_ewm","s_dbpm":"imp_nba_dbpm_ewm","s_season":"imp_nba_bpm_season_shrunk",
      "s_trend":"imp_nba_bpm_trend","s_min":"imp_nba_min_ewm","s_ng_net":"imp_nba_ng_net_rtg_prior",
      "s_onoff":"imp_nba_ng_on_off_shrunk","s_rim":"imp_nba_ng_rim_diff_prior","s_3pt":"imp_nba_ng_3pt_diff_prior",
      "s_team":"imp_nba_net_impact_diff","s_share":"imp_nba_player_share_of_team_impact",
      "s_vacated":"imp_nba_vacated_impact_prevg","s_phys_size":"imp_nba_phys_size_vs_opp_fc",
      "s_phys_rim":"imp_nba_phys_rim_x_soft_rim","s_phys_oreb":"imp_nba_phys_oreb_x_opp_weak_dreb",
      "s_phys_contact":"imp_nba_phys_contact_x_soft_interior"}
    for a,b in mapping.items(): d[a]=sign*d[b].to_numpy(float)
    d["is_yes"]=(sign>0).astype(float)
    return d

def load_f3():
    path=f"{CACHE}/f3_kalshi_panel.parquet"
    if not os.path.exists(path):
        src="/tmp/mr_overnight_20261226/qtl_graded_near_tip.parquet"
        cols=["snapshot_ts_utc","sport","series","game_key","ticker","game_id","game_start_utc","minutes_to_tip",
              "pregame","bid","ask","ask_valid","mid","player","team","proj_minutes","side","line","y","outcome_state"]
        d=pd.read_parquet(src,columns=cols,filters=[("sport","==","NBA")])
        d.to_parquet(path,index=False)
    d=pd.read_parquet(path)
    d["slate_date"]=pd.to_datetime(d.game_start_utc,utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    snap=pd.to_datetime(d.snapshot_ts_utc,utc=True); start=pd.to_datetime(d.game_start_utc,utc=True)
    valid=(d.pregame==True)&(snap<start)&(d.ask_valid==True)&(d.ask>0)&(d.ask<1)&d.mid.notna()&d.y.isin([0,1])
    valid &= ~d.slate_date.isin(["2026-11-28","2026-11-29"])
    d=d[valid].copy()
    d["gid"]=d.game_id.astype(str); d["side"]=d.side.str.upper()
    d["market"]=d["mid"].astype(float); d["season"]=2026
    return d

def ticker_date(tk):
    try:
        return datetime.strptime(tk.split("-")[1][:7],"%y%b%d").strftime("%Y-%m-%d")
    except Exception:
        return None

def load_combos():
    """Stream settled NBA legs; retain the latest recorded grade for each ticker and side."""
    seen={}
    counts=collections.Counter()
    with open(f"{BASE}/data/real_kalshi_combos.jsonl") as f:
        for line in f:
            if not line.strip(): continue
            r=json.loads(line)
            for lg in r.get("legs") or []:
                if not isinstance(lg,dict): continue
                tk=str(lg.get("market_ticker") or lg.get("ticker") or "")
                if not tk.startswith("KXNBA"): continue
                side=str(lg.get("side") or "").upper()
                if side not in ("YES","NO"): continue
                key=(tk,side)
                prev=seen.get(key,{})
                rec=dict(prev)
                rec.update(ticker=tk,side=side,series=tk.split("-")[0])
                ask=lg.get("side_ask")
                if ask is not None:
                    try:
                        ask=float(ask)
                        if 0<ask<1:
                            # Preserve the first recorded entry ask.
                            if "ask" not in rec: rec["ask"]=ask
                    except (TypeError,ValueError): pass
                if lg.get("outcome") in ("hit","miss"):
                    rec["y"]=float(lg["outcome"]=="hit")
                for k in ("player","player_name","pid","proj_minutes"):
                    if lg.get(k) is not None: rec[k]=lg[k]
                seen[key]=rec
    rows=[]
    for rec in seen.values():
        if "ask" in rec and "y" in rec:
            rec["slate_date"]=ticker_date(rec["ticker"])
            if rec["slate_date"] and rec["slate_date"]<"2026-12-26":
                rows.append(rec)
    return pd.DataFrame(rows)

def match_combo_player(row,by_date):
    """Match Kalshi player code TEAM + first initial + surname + jersey number."""
    parts=row["ticker"].split("-")
    if len(parts)<3: return None
    code=parts[2].upper()
    candidates=by_date.get(row["slate_date"],[])
    matches=[]
    for c in candidates:
        if row.get("pid") is not None and str(row["pid"])==c["pid"]:
            return c["pid"]
        name=c["player_norm"].split()
        if not name: continue
        team_aliases={c["team"]}
        reverse={"UTAH":"UTA","NO":"NOP","NY":"NYK","GS":"GSW","SA":"SAS","WSH":"WAS"}
        if c["team"] in reverse: team_aliases.add(reverse[c["team"]])
        first=name[0][0].upper()
        surnames={"".join(name[1:]).upper(),name[-1].upper()}
        for tm in team_aliases:
            for sn in surnames:
                prefix=tm+first+sn
                if code.startswith(prefix) and re.fullmatch(r"\d*",code[len(prefix):]):
                    matches.append((len(prefix),c["pid"]))
    if not matches: return None
    best=max(x[0] for x in matches)
    ids={pid for n,pid in matches if n==best}
    return next(iter(ids)) if len(ids)==1 else None

def set_mr80(d):
    d=d.copy()
    prior=d.imp_nba_min_ewm.astype(float)
    if "proj_minutes" in d:
        proj=pd.to_numeric(d.proj_minutes,errors="coerce")
        mins=proj.where(proj.notna(),prior)
        d["mr80_minutes_source"]=np.where(proj.notna(),"recorded_proj_minutes","prior_minutes_ewm")
    else:
        mins=prior
        d["mr80_minutes_source"]="prior_minutes_ewm"
    d["mr80_minutes"]=mins
    # Fail closed for YES legs if no pregame minutes estimate exists.
    d["mr80_keep"]=~((d.side=="YES") & (mins.isna() | (mins<=18)))
    return d

def add_prop_slices(results,d,label,real):
    price=d.ask if real else d.market
    bands={"all":np.ones(len(d),bool),
           "35_70":((price>=.35)&(price<=.70)).to_numpy(),
           "ge80":(price>=.80).to_numpy()}
    for band,m in bands.items():
        for filt in ("before_mr80","after_mr80"):
            keep=m if filt=="before_mr80" else m&d.mr80_keep.to_numpy(bool)
            results[f"{label}/{band}/{filt}"]=evaluate(d.loc[keep],real_ask=real)

def main():
    p,t,g=load_features()
    t=game_table(p,t,g)
    results={}; folds=[]; coverage={}
    games=build_games(t,g)
    game_models={}
    predictions=[]

    for kind,d in games.items():
        sets=[(s,d[d.season==s]) for s in (2024,2025,2026)]
        o,ff=walk(d,sets,GAME_F,"game_"+kind); folds+=ff
        results[f"games/{kind}/pooled"]=evaluate(o)
        for s in (2024,2025,2026):
            results[f"games/{kind}/{s}"]=evaluate(o[o.season==s])
        if kind=="cushion":
            for k in (5.5,7.5,9.5,11.5,13.5):
                results[f"games/cushion/plus_{k}"]=evaluate(o[o.cushion==k])
        game_models[kind]=d
        predictions.append(o[["gid","slate_date","season","y","market","p_base","p_model"]].assign(cohort="games_"+kind))
        print("games",kind,len(o),flush=True)
    del games; gc.collect()

    f3=load_f3()
    # Real Kalshi game markets, scored by models trained only on earlier seasons.
    for series,kind in (("KXNBAGAME","ml"),("KXNBASPREAD","spread")):
        q=f3[f3.series==series].copy()
        rows=[]
        gd=g.set_index("gid")
        ti=t.set_index(["gid","team"])
        for r in q.itertuples(index=False):
            if r.gid not in gd.index: continue
            game=gd.loc[r.gid]
            if game.date!=r.slate_date: continue
            code=str(r.ticker).split("-")[-1]
            m=re.match(r"([A-Z]+)",code)
            if not m: continue
            tm=nt(m.group(1))
            if tm not in (game.home,game.away): continue
            if (r.gid,tm) not in ti.index: continue
            feat=ti.loc[(r.gid,tm)]
            sign=1. if r.side=="YES" else -1.
            rec=r._asdict()
            for c in GAME_F: rec[c]=float(feat[c])*sign
            rec["contract_team"]=tm
            fav=None
            if np.isfinite(game.spread_home) and game.spread_home!=0:
                fav=game.home if game.spread_home<0 else game.away
            rec["fav_cushion"]=bool(series=="KXNBASPREAD" and r.side=="NO" and fav is not None and tm!=fav)
            rows.append(rec)
        q=pd.DataFrame(rows)
        coverage[f"f3_{series}"]=dict(input=int((f3.series==series).sum()),matched=int(len(q)))
        if len(q):
            o,ff=walk(game_models[kind],[(2026,q)],GAME_F,"f3_"+kind); folds+=ff
            if kind=="ml":
                results["games/f3_kalshi_ml"]=evaluate(o,True)
            else:
                results["games/f3_kalshi_spread"]=evaluate(o,True)
                results["games/f3_kalshi_fav_cushion"]=evaluate(o[o.fav_cushion],True)
                for band,mask in {
                    "35_70":(o.ask>=.35)&(o.ask<=.70),
                    "ge80":o.ask>=.80}.items():
                    results[f"games/f3_kalshi_fav_cushion/{band}"]=evaluate(o[o.fav_cushion&mask],True)
            predictions.append(o[["gid","slate_date","season","y","market","p_base","p_model"]].assign(cohort="f3_"+kind))
    del game_models; gc.collect()

    # Historical player props.
    base=pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nba_base.parquet",
        columns=["gid","pid","date_et","season","market","line","nv_over","over"])
    base["gid"]=base.gid.astype(str); base["pid"]=base.pid.astype(str)
    base["slate_date"]=pd.to_datetime(base.date_et).dt.strftime("%Y-%m-%d")
    base["season"]=base.season.astype(str).str[:4].astype(int)
    base["market"]=base.market.str.replace("^player_","",regex=True)
    pc=[c for c in p.columns if c.startswith("imp_nba_")]
    feat=p[["gid","pid","slate_date","season","team","player_norm"]+pc].copy()
    j=base.merge(feat.drop(columns="season"),on=["gid","pid","slate_date"],how="inner",validate="many_to_one")
    coverage["historical_props"]=dict(input=len(base),matched=len(j))
    parts=[]
    for side in ("YES","NO"):
        z=j.copy(); z["side"]=side
        z["market"]=z.nv_over if side=="YES" else 1-z.nv_over
        z["y"]=z.over if side=="YES" else 1-z.over
        parts.append(z)
    hist=pd.concat(parts,ignore_index=True).rename(columns={"market":"market_unused"})
    # Preserve the prop type under a separate name before replacing market probability.
    # The loop above overwrote 'market'; recover it from the repeated original rows.
    hist["prop_type"]=np.concatenate([j.market.to_numpy(),j.market.to_numpy()])
    hist=hist.rename(columns={"market_unused":"market"})
    hist=prop_features(hist)
    hist=set_mr80(hist)
    del base,j,parts; gc.collect()

    ho,ff=walk(hist,[(s,hist[hist.season==s]) for s in (2024,2025)],PROP_F,"props_historical")
    folds+=ff
    add_prop_slices(results,ho,"props/historical",False)
    for s in (2024,2025):
        results[f"props/historical/{s}/after_mr80"]=evaluate(ho[(ho.season==s)&ho.mr80_keep])
    print("historical props",len(ho),flush=True)

    # Historical offered prices in fbq015. These are sportsbook prices, not Kalshi quotes.
    legs=pd.read_parquet(f"{BASE}/research/freebuff_runs/fbq015_legs.parquet",
        columns=["sport","date","gid","pid","market","line","side","ask","hit"],filters=[("sport","==","NBA")])
    legs["gid"]=legs.gid.astype(str); legs["pid"]=legs.pid.astype(str)
    legs["side"]=legs.side.str.upper()
    legs["prop_type"]=legs.market.str.replace("^player_","",regex=True)
    legs["slate_date"]=pd.to_datetime(legs.date).dt.strftime("%Y-%m-%d")
    legs["line_key"]=legs.line.astype(float).round(4)
    ho["line_key"]=ho.line.astype(float).round(4)
    keys=["gid","pid","slate_date","prop_type","line_key","side"]
    dup=int(legs.duplicated(keys).sum())
    legs=legs.drop_duplicates(keys,keep="first")
    lj=ho.merge(legs[keys+["ask","hit"]],on=keys,how="inner",validate="one_to_one")
    lj=lj[(lj.ask>0)&(lj.ask<1)].copy()
    mismatch=int((lj.y!=lj.hit).sum())
    if mismatch: raise AssertionError(f"fbq015 outcome mismatches: {mismatch}")
    coverage["fbq015"]=dict(input=len(legs),matched_oos=len(lj),duplicates_removed=dup,
                            price_type="historical offered asks recorded in fbq015; Kalshi ceiling fee applied")
    add_prop_slices(results,lj,"props/fbq015",True)
    del legs,lj; gc.collect()

    # Full multi-date F3 real Kalshi panel.
    fp=f3[f3.series.isin(["KXNBAPTS","KXNBAREB","KXNBAAST","KXNBA3PT"])].copy()
    fp["player_norm"]=fp.player.map(norm_name)
    f26=feat[(feat.season==2026)].copy()
    ambiguous=f26.duplicated(["slate_date","player_norm"],keep=False)
    f26=f26[~ambiguous]
    fj=fp.drop(columns=["gid","season","team"]).merge(
        f26,on=["slate_date","player_norm"],how="inner",validate="many_to_one")
    # Verify ESPN game id as well as ET date.
    fj=fj[fj.gid==fj.game_id.astype(str)].copy()
    coverage["f3_kalshi_props"]=dict(input=len(fp),matched=len(fj),dates=int(fj.slate_date.nunique()),
                                    date_min=str(fj.slate_date.min()),date_max=str(fj.slate_date.max()))
    fj=set_mr80(prop_features(fj))
    fo,ff=walk(hist,[(2026,fj)],PROP_F,"props_f3_kalshi"); folds+=ff
    add_prop_slices(results,fo,"props/f3_kalshi",True)
    print("f3 props",len(fo),flush=True)

    # User-requested real combo log, evaluated separately because it is a selected subset.
    cb=load_combos()
    prop_series=["KXNBA"+x+y for x in ("PTS","REB","AST","3PT","PRA","STL","BLK") for y in ("","PROT")]
    cb=cb[cb.series.isin(prop_series)&(cb.slate_date>="2026-10-20")].copy()
    by_date={}
    for r in f26[["slate_date","pid","team","player_norm"]].to_dict("records"):
        by_date.setdefault(r["slate_date"],[]).append(r)
    cb["pid"]=[match_combo_player(r,by_date) for r in cb.to_dict("records")]
    matched=cb[cb.pid.notna()].copy()
    cj=matched.merge(f26,on=["slate_date","pid"],how="inner",validate="many_to_one")
    cj["market"]=cj.ask.astype(float)  # only the recorded side ask is consistently available
    cj=set_mr80(prop_features(cj))
    coverage["real_kalshi_combos_props"]=dict(input=len(cb),matched=len(cj),
        dates=int(cj.slate_date.nunique()),baseline="recorded side ask; combo log does not consistently contain midpoint")
    if len(cj):
        co,ff=walk(hist,[(2026,cj)],PROP_F,"props_real_combos"); folds+=ff
        add_prop_slices(results,co,"props/real_combos",True)
        predictions.append(co[["gid","slate_date","season","y","market","p_base","p_model"]].assign(cohort="props_real_combos"))

    for label,o in (("props_historical",ho),("props_f3_kalshi",fo)):
        predictions.append(o[["gid","slate_date","season","y","market","p_base","p_model"]].assign(cohort=label))

    ntests=adjust(results)
    passed=[]
    for name,r in results.items():
        if not r.get("n"): continue
        db=r["delta_brier"]; dl=r["delta_logloss"]
        ok=db["estimate"]<0 and dl["estimate"]<0 and db["ci95"][1]<0 and dl["ci95"][1]<0 and db["bh_q"]<=.05 and dl["bh_q"]<=.05
        r["predictive_pass"]=bool(ok)
        if ok: passed.append(name)

    pd.concat(predictions,ignore_index=True).to_parquet(f"{OUT}/oos_predictions.parquet",index=False)
    with open(f"{OUT}/build_audit.json") as f: build=json.load(f)
    with open(f"{OUT}/pbp_audit.json") as f: pbp=json.load(f)
    with open(f"{OUT}/source_audit.json") as f: sources=json.load(f)
    result=dict(generated_at=subprocess.check_output(["date","+%Y-%m-%d %H:%M:%S %Z"],text=True).strip(),
        live_wiring=False,bootstrap=dict(B=B,primary_cluster="game",secondary_cluster="ET slate_date"),
        fee="ceil(0.07*P*(1-P)*100)/100 per contract",
        selection_rule="buy one contract when model probability > real ask + fee",
        guardrails=dict(et_slate_date=True,synthetic_ask_roi=False,maker_fill_claims=False),
        mr80="Exclude NBA YES player props when recorded pregame proj_minutes <= 18; fallback to prior minutes EWMA. Applied to every price band.",
        multiplicity=dict(tests=ntests,methods=["Benjamini-Hochberg","Holm"]),
        build=build,pbp=pbp,sources=sources,coverage=coverage,folds=folds,results=results,
        predictive_passes=passed,promotion="NO PROMOTION / 0 live wiring")
    with open(f"{OUT}/results.json","w") as f: json.dump(result,f,indent=2,allow_nan=False)
    print("done",len(results),"tests",ntests,"predictive passes",passed,flush=True)

if __name__=="__main__":
    main()
