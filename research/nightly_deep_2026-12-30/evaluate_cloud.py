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

current_results=results
results={}
for z in jl("previous_results.jsonl.gz"):
    if z.get("result") in ("yes","no") and z.get("status") in ("settled","finalized","determined"):
        results[z["ticker"]]=z["result"]
for t,v in current_results.items():
    if t in results and results[t]!=v:
        counts["conflicting_previous_results"]+=1
    elif t not in results:
        results[t]=v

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
        if not d or d > "2026-12-29" or d < "2026-10-01": continue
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


# Native public Kalshi settlements for tracker tickers still missing a result.
import urllib.request, urllib.parse, time
from concurrent.futures import ThreadPoolExecutor
missing_events=set()
for r in jl("tracker_log.jsonl.gz"):
    tick=r.get("ticker")
    if not tick or r.get("src")!="live" or tick in results: continue
    try:
        tip=pd.Timestamp(r["tip"])
        date=tip.tz_convert("America/Los_Angeles").strftime("%Y-%m-%d")
    except Exception: continue
    if "2026-11-01"<=date<="2026-12-29":
        missing_events.add(r.get("event") or "-".join(tick.split("-")[:2]))

def fetch_event(ev):
    got=[]; cursor=""
    for page in range(10):
        q={"limit":1000,"event_ticker":ev}
        if cursor: q["cursor"]=cursor
        url="https://api.elections.kalshi.com/trade-api/v2/markets?"+urllib.parse.urlencode(q)
        err=None
        for attempt in range(7):
            try:
                req=urllib.request.Request(url,headers={"User-Agent":"master-betting-research/1.0","Accept":"application/json"})
                with urllib.request.urlopen(req,timeout=30) as resp:
                    data=json.loads(resp.read())
                err=None; break
            except Exception as e:
                err=str(e); time.sleep(1+2*attempt)
        if err: return ev,got,err
        for m in data.get("markets",[]):
            got.append(dict(ticker=m.get("ticker"),result=m.get("result"),status=m.get("status"),
                            settlement_value_dollars=m.get("settlement_value_dollars")))
        cursor=data.get("cursor")
        if not cursor: break
    return ev,got,None

fetch_errors={}
native=[]
if os.path.exists(I/"disable_fetch"):
    missing_events=set()
with ThreadPoolExecutor(max_workers=3) as pool:
    for evn,got,err in pool.map(fetch_event,sorted(missing_events)):
        if err: fetch_errors[evn]=err
        for m in got:
            native.append(m)
            if m["result"] in ("yes","no") and m["status"] in ("settled","finalized","determined"):
                if m["ticker"] not in results:
                    results[m["ticker"]]=m["result"]; counts["native_kalshi_additions"]+=1
            else:
                counts["native_kalshi_nonbinary_or_open"]+=1
with gzip.open(O/"native_kalshi_results.jsonl.gz","wt") as f:
    for m in native: f.write(json.dumps(m)+"\n")
print("fetched events",len(missing_events),"markets",len(native),"errors",len(fetch_errors),flush=True)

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
        if not ("2026-11-01"<=date<="2026-12-29"): continue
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
windows={"all":T,"dec29":T[T.date=="2026-12-29"],"dec28":T[T.date=="2026-12-28"],"dec27_29":T[T.date>="2026-12-27"],
         "dec16_23":T[(T.date>="2026-12-16")&(T.date<="2026-12-23")]}
for w,D in windows.items():
    out["tracker"][w]={"ALL":metrics(D)}
    for sp,d in D.groupby("sport"):
        out["tracker"][w][sp]=metrics(d)
        for mk,e in d.groupby("market"):
            if len(e)>=10:
                out["tracker"][w][f"{sp}|{mk}"]=metrics(e,ci=(w in ("all","dec27_29","dec29")))

out["versions_dec29"]={}
for (sp,v),d in windows["dec29"].groupby(["sport","model_version"]):
    if len(d)>=10: out["versions_dec29"][f"{sp}|{v}"]=metrics(d,ci=False)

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
for w,D in {"all":P,"dec29":P[P.date=="2026-12-29"],"dec28":P[P.date=="2026-12-28"],"dec27_29":P[P.date>="2026-12-27"]}.items():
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


prev_frozen=json.loads((I/"previous_frozen_calibration.json").read_text())
previous_keys={}
previous_frames={}
for source in ("tracker","placed"):
    pf=pd.read_csv(I/f"previous_{source}_rows.csv.gz")
    previous_frames[source]=pf
    previous_keys[source]=set(zip(pf.ticker,pf.side))

def compare(z,w):
    return dict(w=w,before=metrics(z,"p",False),after=metrics(z,"q",False),
        after_minus_before_brier=boot(z,(z.q-z.y)**2-(z.p-z.y)**2),
        after_minus_before_ll=boot(z,llv(z.y,z.q)-llv(z.y,z.p)))

out["refits"]={}
frozen={}
for source,D in (("placed",P),("tracker",T)):
    D=D.dropna(subset=["p"])
    for k,mask in cells(D).items():
        d=D[mask].copy()
        key=f"{source}|{k}"
        if len(d)==0:
            out["refits"][key]={"n":0}; continue
        prevkeys=previous_keys[source]
        isnew=np.array([(t,s) not in prevkeys for t,s in zip(d.ticker,d.side)],dtype=bool)
        r={"all":metrics(d),"new_since_last_night":int(isnew.sum()),
           "dec29":int((d.date=="2026-12-29").sum()),
           "new_rows":metrics(d[isnew]),"dec29_rows":metrics(d[d.date=="2026-12-29"])}
        if key in prev_frozen:
            pw=float(prev_frozen[key]["w"])
            for label,mask2 in (("previous_frozen_on_new",isnew),("previous_frozen_on_dec29",(d.date=="2026-12-29").to_numpy())):
                z=d[mask2].copy()
                if len(z):
                    z["q"]=z.ask+pw*(z.p-z.ask)
                    r[label]=compare(z,pw)
        old=d[d.date<="2026-12-23"]; new=d[d.date>"2026-12-23"].copy()
        if len(old)>=30 and len(new)>0:
            w=fitw(old); new["q"]=new.ask+w*(new.p-new.ask)
            r["forward_dec24_27"]=dict(w=w,train_n=int(len(old)),before=metrics(new,"p",False),after=metrics(new,"q",False),
                after_minus_before_brier=boot(new,(new.q-new.y)**2-(new.p-new.y)**2),
                after_minus_before_ll=boot(new,llv(new.y,new.q)-llv(new.y,new.p)))
        if len(d)>=30 and r["new_since_last_night"]>0:
            r["walk_forward"]=wf(d)
            frozen[key]=dict(w=fitw(d),n=int(len(d)),games=int(d.game.nunique()),fit_through=str(d.date.max()),
                             form="q=ask+w*(served_p-ask)",live=False)
        elif key in prev_frozen:
            frozen[key]=dict(prev_frozen[key],carried_forward=True)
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


out["fetch_errors"]=fetch_errors
out["fetch_events"]=len(missing_events)
out["reconciliation"]={}
out["new_rows"]={}
out["roi_ci"]={}
def roi_ci(d,edge=False,B=1000):
    d=d.dropna(subset=["p","ask","y"])
    a=d.ask.to_numpy(float); y=d.y.to_numpy(float)
    cost=a+np.ceil(np.round(.07*a*(1-a)*100,9))/100
    mask=(d.p.to_numpy(float)>cost) if edge else np.ones(len(d),bool)
    if not mask.any(): return None
    g=pd.DataFrame({"g":d.game.astype(str).to_numpy()[mask],"profit":(y-cost)[mask],"cost":cost[mask]}).groupby("g")[["profit","cost"]].sum()
    if len(g)<5: return None
    rng=np.random.default_rng(20261228)
    idx=rng.integers(0,len(g),(B,len(g)))
    b=g.profit.to_numpy()[idx].sum(1)/g.cost.to_numpy()[idx].sum(1)
    return [round(float(x),5) for x in np.quantile(b,[.025,.975])]

for source,D in (("tracker",T),("placed",P)):
    pk=previous_keys[source]
    isnew=np.array([(t,s) not in pk for t,s in zip(D.ticker,D.side)],dtype=bool)
    N=D[isnew]
    cur=D.set_index(["ticker","side"])
    old=previous_frames[source].set_index(["ticker","side"])
    common=old.index.intersection(cur.index)
    rec=dict(previous=len(old),current=len(D),common=len(common),added=int(isnew.sum()),removed=int(len(old.index.difference(cur.index))))
    for col in ("p","ask","y"):
        x=pd.to_numeric(old.loc[common,col],errors="coerce").to_numpy(float)
        y=pd.to_numeric(cur.loc[common,col],errors="coerce").to_numpy(float)
        rec["changed_"+col]=int((~np.isclose(x,y,equal_nan=True,atol=1e-9)).sum())
    out["reconciliation"][source]=rec
    out["new_rows"][source]={}
    for sp,d in N.groupby("sport"):
        out["new_rows"][source][sp]=metrics(d)
        for mk,e in d.groupby("market"):
            out["new_rows"][source][f"{sp}|{mk}"]=metrics(e)
    out["roi_ci"][source]={}
    for w,E in (("all",D),("dec29",D[D.date=="2026-12-29"])):
        for sp,d in list(E.groupby("sport"))+([("ALL",E)] if source=="tracker" else []):
            out["roi_ci"][source][f"{w}|{sp}"]=dict(all=roi_ci(d),edge=roi_ci(d,True))

out["v5_dec29"]={}
for k,f in v5.items():
    sp,mk=k.split("|")
    d=T[(T.sport==sp)&(T.market==mk)&(T.date=="2026-12-29")].copy()
    if len(d):
        d["q"]=d.ask+f["w"]*(d.p-d.ask)
        out["v5_dec29"][k]=compare(d,float(f["w"]))

# Price bands for game lines; a proxy for off-main rungs, not an official alternate-line label.
out["tail_game_lines"]={}
for source,D in (("placed",P),("tracker",T)):
    D=D.dropna(subset=["p"])
    for sp in ("nba","nhl"):
      for kind,suffix in (("spread","SPREAD"),("total","TOTAL"),("teamtotal","TEAMTOTAL")):
        base=D.series==f"KX{sp.upper()}{suffix}"
        for label,m in (("safe_tail",D.ask>=.80),("middle",(D.ask>.20)&(D.ask<.80)),("longshot",D.ask<=.20)):
            d=D[base&m]
            if len(d): out["tail_game_lines"][f"{source}|{sp}_{kind}|{label}"]=metrics(d)

out["reliability"]={}
bins=[0,.2,.4,.6,.8,.9,.95,1.000001]
for source,D in (("tracker",T),("placed",P)):
  for w,E in (("all",D),("dec29",D[D.date=="2026-12-29"])):
    E=E.dropna(subset=["p"])
    for sp,d in E.groupby("sport"):
      for lo,hi in zip(bins[:-1],bins[1:]):
        z=d[(d.p>=lo)&(d.p<hi)]
        if len(z):
          out["reliability"][f"{source}|{w}|{sp}|{lo:.2f}-{min(hi,1):.2f}"]=dict(
             n=int(len(z)),games=int(z.game.nunique()),mean_p=round(float(z.p.mean()),5),
             mean_ask=round(float(z.ask.mean()),5),hit=round(float(z.y.mean()),5),
             hit_minus_p=boot(z,z.y-z.p))

out["date_game_overlap"]={}
for source,D in (("tracker",T),("placed",P)):
    n=D.groupby(["sport","game"]).date.nunique()
    out["date_game_overlap"][source]=int((n>1).sum())

unsettled=collections.Counter(); seen=set()
for r in jl("tracker_log.jsonl.gz"):
    tick=r.get("ticker"); side=r.get("side")
    if not tick or r.get("src")!="live" or tick in results or (tick,side) in seen: continue
    seen.add((tick,side))
    try: date=pd.Timestamp(r["tip"]).tz_convert("America/Los_Angeles").strftime("%Y-%m-%d")
    except Exception: continue
    if date>="2026-12-24": unsettled[f"{date}|{r.get('sport')}|{r.get('market')}"]+=1
out["unsettled_tracker"]=dict(unsettled)

try:
    f=pq.ParquetFile(I/"kalshi_settled_with_quotes.parquet")
    out["extra_schema"]=dict(rows=f.metadata.num_rows,columns=[f"{x.name}:{x.type}" for x in f.schema_arrow])
    out["extra_sample"]=next(f.iter_batches(batch_size=3)).to_pylist()
except Exception as e:
    out["extra_schema"]=str(e)


# All model versions since the Dec 28 run, and daily sport series.
out["versions_since_dec28"]={}
for source,D in (("tracker",T),("placed",P)):
 for (sp,v),d in D[(D.date>="2026-12-28")].dropna(subset=["p"]).groupby(["sport","model_version"]):
  out["versions_since_dec28"][f"{source}|{sp}|{v}"]=metrics(d)
out["daily_since_dec28"]={}
for source,D in (("tracker",T),("placed",P)):
 for (date,sp),d in D[D.date>="2026-12-24"].dropna(subset=["p"]).groupby(["date","sport"]):
  if len(d): out["daily_since_dec28"][f"{source}|{date}|{sp}"]=metrics(d,ci=False)

# Games must not appear on both sides of a daily walk-forward split.
out["walk_forward_game_overlap"]={}
for source,D in (("tracker",T),("placed",P)):
 seen=set(); overlap=set()
 for date,d in D.dropna(subset=["p"]).groupby("date"):
  games=set(zip(d.sport,d.game.astype(str)))
  overlap |= seen & games
  seen |= games
 out["walk_forward_game_overlap"][source]=len(overlap)

with gzip.open(O/"combined_results.jsonl.gz","wt") as f:
    for t,v in results.items():
        f.write(json.dumps(dict(ticker=t,result=v,status="settled"))+"\n")
T.to_csv(O/"tracker_rows.csv.gz",index=False,compression="gzip")
P.to_csv(O/"placed_rows.csv.gz",index=False,compression="gzip")
(O/"evaluation.json").write_text(json.dumps(out,indent=1,default=str))
(O/"frozen_calibration_candidates.json").write_text(json.dumps(frozen,indent=1))
print(json.dumps({"tracker":len(T),"placed":len(P),"counts":dict(counts)}))
