#!/usr/bin/env python3
import os, json, gzip, re, datetime as dt, collections, math
from pathlib import Path
import numpy as np
import pandas as pd

I = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
O = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))

def jl(name):
    p = I / name
    op = gzip.open if name.endswith(".gz") else open
    with op(p, "rt") as f:
        for l in f:
            try:
                yield json.loads(l)
            except ValueError:
                counts["bad_json_" + name] += 1

counts = collections.Counter()
def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

results = {}
for z in jl("results.jsonl"):
    if z.get("result") in ("yes", "no") and z.get("status") in ("settled", "finalized", "determined"):
        results[z["ticker"]] = z["result"]

latest = {}
for z in jl("combos.jsonl.gz"):
    if z.get("row_type") == "leg_grades" and z.get("ticker"):
        latest[z["ticker"]] = z

M = {m:i+1 for i,m in enumerate(["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"])}
def tdate(t):
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)", t)
    if not m or m.group(2) not in M: return None
    try: return dt.date(2000+int(m.group(1)), M[m.group(2)], int(m.group(3))).isoformat()
    except ValueError: return None

def sport_of(t):
    s = t.split("-")[0]
    for pre, sp in [("KXNBA","nba"),("KXNHL","nhl"),("KXNFL","nfl"),("KXNCAAF","ncaaf"),("KXNCAAMB","ncaab"),("KXNCAAB","ncaab"),("KXNCAAWB","ncaaw"),("KXMLB","mlb")]:
        if s.startswith(pre): return sp
    return "other"

placed = {}
for z in latest.values():
    for a in z.get("legs", []) or []:
        t = a.get("market_ticker") or ""
        s = a.get("side")
        d = tdate(t)
        if not d or d > "2026-12-26" or d < "2026-10-01": continue
        if a.get("result") in ("yes","no") and a.get("market_status") in ("settled","finalized","determined"):
            if t in results and results[t] != a["result"]:
                counts["conflicting_results"] += 1
            elif t not in results:
                results[t] = a["result"]
                counts["leg_grade_additions"] += 1
        if a.get("outcome") not in ("hit","miss") or s not in ("yes","no"): continue
        p = a.get("p_cal") if num(a.get("p_cal")) else a.get("model_p")
        ask = a.get("side_ask")
        if not num(ask) or not 0 < ask < 1: continue
        parts = t.split("-")
        placed[(t,s)] = dict(ticker=t, side=s, series=parts[0], sport=sport_of(t), date=d,
            game=parts[1] if len(parts)>1 else t, p=float(p) if num(p) and 0<=p<=1 else np.nan,
            raw=float(a["model_p"]) if num(a.get("model_p")) else np.nan,
            ask=float(ask), bid=np.nan, y=int(a["outcome"]=="hit"), market=parts[0],
            model_version=str(a.get("model_source")))

# Dec 26 ESPN-settled forward tracker cohort from round 549.
d26 = pd.read_csv(I/"legs_dec26.csv")
d26 = d26[d26.y.isin([0,1]) & d26.exclude_reason.isna()]
for r in d26.itertuples():
    v = "yes" if int(r.settled_yes)==1 else "no"
    if r.ticker in results and results[r.ticker] != v:
        counts["dec26_conflict"] += 1
    elif r.ticker not in results:
        results[r.ticker] = v
        counts["dec26_additions"] += 1

rows = {}
for r in jl("tracker_log.jsonl.gz"):
    try:
        tick=r["ticker"]; side=r.get("side"); ask=r.get("ask")
        if tick not in results or side not in ("yes","no"): continue
        if r.get("src")!="live":
            counts["non_live"] += 1; continue
        tip=pd.Timestamp(r["tip"]); t=pd.Timestamp(r["logged_at"])
        if tip.tzinfo is None or t.tzinfo is None:
            counts["naive_time"] += 1; continue
        if t>=tip:
            counts["posttip"] += 1; continue
        date=tip.tz_convert("America/Los_Angeles").strftime("%Y-%m-%d")
        if not ("2026-11-01"<=date<="2026-12-26"): continue
        p=r.get("cal_p")
        if not num(p): p=r.get("model_p")
        if not num(p) or not 0<=p<=1 or not num(ask) or not 0<ask<1: continue
        gid=r.get("game_id")
        if gid is None: continue
        key=(tick,side)
        if key in rows and rows[key]["_t"]>t: continue
        rows[key]=dict(ticker=tick,side=side,series=tick.split("-")[0],sport=str(r.get("sport","")).lower(),
            market=str(r.get("market","")),date=date,game=str(gid),p=float(p),
            raw=float(r["model_p"]) if num(r.get("model_p")) else np.nan,
            ask=float(ask),bid=float(r["bid"]) if num(r.get("bid")) else np.nan,
            y=int(results[tick]==side),model_version=str(r.get("model_version")),
            player=r.get("player"),team=r.get("team"),teams=r.get("teams"),threshold=r.get("threshold"),
            proj_min=r.get("proj_min"),logged_at=str(t),tip=str(tip),_t=t)
    except (ValueError,TypeError,KeyError):
        counts["invalid_tracker"] += 1

T=pd.DataFrame(rows.values()).drop(columns=["_t"])
P=pd.DataFrame(placed.values())

def llv(y,p):
    p=np.clip(np.asarray(p,float),.001,.999); y=np.asarray(y,float)
    return -y*np.log(p)-(1-y)*np.log1p(-p)

def boot(d, vals, B=1000):
    g=pd.DataFrame({"g":d["game"].astype(str).to_numpy(),"v":np.asarray(vals,float)}).groupby("g")["v"].agg(["sum","count"])
    point=float(np.mean(vals))
    if len(g)<5: return [round(point,6),None]
    s=g["sum"].to_numpy(); n=g["count"].to_numpy()
    rng=np.random.default_rng(20261227)
    idx=rng.integers(0,len(g),(B,len(g)))
    b=s[idx].sum(1)/n[idx].sum(1)
    return [round(point,6),[round(float(x),6) for x in np.quantile(b,[.025,.975])]]

def metrics(d, col="p", ci=True):
    d=d.dropna(subset=[col,"ask","y"])
    if len(d)==0: return {"n":0}
    y=d.y.to_numpy(float); p=d[col].to_numpy(float); a=d.ask.to_numpy(float)
    fee=np.ceil(np.round(0.07*a*(1-a)*100,9))/100
    cost=a+fee; profit=y-cost
    edge=p>cost
    out=dict(n=int(len(d)),games=int(d.game.nunique()),dates=int(d.date.nunique()),
        first=str(d.date.min()),last=str(d.date.max()),
        hit=round(float(y.mean()),5),mean_p=round(float(p.mean()),5),mean_ask=round(float(a.mean()),5),
        brier=round(float(np.mean((p-y)**2)),6),brier_ask=round(float(np.mean((a-y)**2)),6),
        ll=round(float(llv(y,p).mean()),6),ll_ask=round(float(llv(y,a).mean()),6),
        roi_all=round(float(profit.sum()/cost.sum()),5),
        edge_n=int(edge.sum()),
        roi_edge=round(float(profit[edge].sum()/cost[edge].sum()),5) if edge.any() else None)
    db=(p-y)**2-(a-y)**2; dl=llv(y,p)-llv(y,a)
    out["db"]=boot(d,db) if ci else [round(float(db.mean()),6),None]
    out["dll"]=boot(d,dl) if ci else [round(float(dl.mean()),6),None]
    return out

grid=np.linspace(0,1,101)
def fitw(d):
    y=d.y.to_numpy(float); p=d.p.to_numpy(float); a=d.ask.to_numpy(float)
    losses=np.array([llv(y,a+w*(p-a)).mean() for w in grid])
    return float(grid[int(np.argmin(losses))])

def wf(d, min_dates=3, min_n=30):
    d=d.dropna(subset=["p"]).copy()
    if len(d)==0: return {"n":0}
    scored=[]; weights={}
    for date in sorted(d.date.unique()):
        tr=d[d.date<date]
        if tr.date.nunique()<min_dates or len(tr)<min_n: continue
        w=fitw(tr); weights[date]=w
        te=d[d.date==date].copy()
        te["q"]=te.ask+w*(te.p-te.ask)
        scored.append(te)
    if not scored: return {"n":0}
    S=pd.concat(scored)
    return dict(before=metrics(S,"p",False),after=metrics(S,"q",False),
        after_minus_before_brier=boot(S,(S.q-S.y)**2-(S.p-S.y)**2),
        after_minus_before_ll=boot(S,llv(S.y,S.q)-llv(S.y,S.p)),
        last_weight=list(weights.values())[-1])

out={"counts":dict(counts)}
out["tracker_dates"]={str(k):int(v) for k,v in T.groupby("date").size().items()}
out["tracker"]={}
windows={"all":T,"dec26":T[T.date=="2026-12-26"],"dec24_26":T[T.date>="2026-12-24"],
         "dec16_23":T[(T.date>="2026-12-16")&(T.date<="2026-12-23")]}
for w,D in windows.items():
    out["tracker"][w]={"ALL":metrics(D)}
    for sp,d in D.groupby("sport"):
        out["tracker"][w][sp]=metrics(d)
        for mk,e in d.groupby("market"):
            if len(e)>=10:
                out["tracker"][w][f"{sp}|{mk}"]=metrics(e,ci=(w in ("all","dec24_26")))

out["versions_dec24_26"]={}
for (sp,v),d in windows["dec24_26"].groupby(["sport","model_version"]):
    if len(d)>=10: out["versions_dec24_26"][f"{sp}|{v}"]=metrics(d,ci=False)

out["tracker_wf"]={}
for (sp,mk),d in T.groupby(["sport","market"]):
    if len(d)>=100: out["tracker_wf"][f"{sp}|{mk}"]=wf(d)

v5=json.loads((I/"frozen_refits_v5.json").read_text())["fits"]
out["v5_forward"]={}
for k,f in v5.items():
    sp,mk=k.split("|")
    d=T[(T.sport==sp)&(T.market==mk)&(T.date>"2026-12-16")].copy()
    if len(d):
        d["q"]=d.ask+f["w"]*(d.p-d.ask)
        out["v5_forward"][k]=dict(w=f["w"],served=metrics(d,"p",False),frozen=metrics(d,"q",False),
            frozen_minus_served_brier=boot(d,(d.q-d.y)**2-(d.p-d.y)**2),
            frozen_minus_served_ll=boot(d,llv(d.y,d.q)-llv(d.y,d.p)))

out["placed"]={}
for w,D in {"all":P,"dec26":P[P.date=="2026-12-26"],"dec24_26":P[P.date>="2026-12-24"]}.items():
    out["placed"][w]={}
    for sp,d in D.groupby("sport"):
        y=d.y.to_numpy(float); a=d.ask.to_numpy(float)
        cost=a+np.ceil(np.round(.07*a*(1-a)*100,9))/100
        out["placed"][w][sp]=dict(all_priced=dict(n=int(len(d)),games=int(d.game.nunique()),
            hit=round(float(y.mean()),5),mean_ask=round(float(a.mean()),5),
            roi_all=round(float((y-cost).sum()/cost.sum()),5)),modeled=metrics(d))

def cells(D):
    c={}
    for sp in ("nba","nhl"):
        for kind,suffix in (("spread","SPREAD"),("total","TOTAL"),("teamtotal","TEAMTOTAL")):
            c[f"{sp}_{kind}"]=D.series==f"KX{sp.upper()}{suffix}"
    c["nba_95"]=(D.sport=="nba")&(D.p>=.95)
    c["nfl_80_90"]=(D.sport=="nfl")&(D.p>=.80)&(D.p<.90)
    c["cfb_all"]=D.sport=="ncaaf"
    return c

out["refits"]={}
frozen={}
for source,D in (("placed",P),("tracker",T)):
    D=D.dropna(subset=["p"])
    for k,mask in cells(D).items():
        d=D[mask].copy()
        key=f"{source}|{k}"
        if len(d)==0:
            out["refits"][key]={"n":0}; continue
        r={"all":metrics(d),"new_since_dec16":int((d.date>"2026-12-16").sum()),
           "new_since_dec23":int((d.date>"2026-12-23").sum()),
           "dec26":int((d.date=="2026-12-26").sum())}
        old=d[d.date<="2026-12-23"]; new=d[d.date>"2026-12-23"].copy()
        if len(old)>=30 and len(new)>0:
            w=fitw(old); new["q"]=new.ask+w*(new.p-new.ask)
            r["forward_dec24_26"]=dict(w=w,train_n=int(len(old)),before=metrics(new,"p",False),after=metrics(new,"q",False),
                after_minus_before_brier=boot(new,(new.q-new.y)**2-(new.p-new.y)**2),
                after_minus_before_ll=boot(new,llv(new.y,new.q)-llv(new.y,new.p)))
        if len(d)>=30 and r["new_since_dec23"]>0:
            r["walk_forward"]=wf(d)
            frozen[key]=dict(w=fitw(d),n=int(len(d)),games=int(d.game.nunique()),fit_through=str(d.date.max()),
                             form="q=ask+w*(served_p-ask)",live=False)
        out["refits"][key]=r

out["raw_nba95"]={}
for source,D in (("placed",P),("tracker",T)):
    d=D[(D.sport=="nba")&(D.raw>=.95)]
    out["raw_nba95"][source]=metrics(d,"raw")

# Schema inventory for the subsequent experiment; no outcomes are analyzed here.
import pyarrow.parquet as pq
schemas={}
for p in sorted(I.glob("*.parquet")):
    f=pq.ParquetFile(p)
    schemas[p.name]=dict(rows=f.metadata.num_rows,columns=[f"{x.name}:{x.type}" for x in f.schema_arrow])
out["schemas"]=schemas

T.to_csv(O/"tracker_rows.csv.gz",index=False,compression="gzip")
P.to_csv(O/"placed_rows.csv.gz",index=False,compression="gzip")
(O/"evaluation.json").write_text(json.dumps(out,indent=1,default=str))
(O/"frozen_calibration_candidates.json").write_text(json.dumps(frozen,indent=1))
print(json.dumps({"tracker":len(T),"placed":len(P),"counts":dict(counts)}))
